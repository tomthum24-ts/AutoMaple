using Gma.System.MouseKeyHook;
using Newtonsoft.Json;
using OpenCvSharp;
using System.Diagnostics;
using System.IO.Ports;
using System.Runtime.InteropServices;
using System.Security.Principal;

namespace AutoGame
{
    public partial class Form1 : Form
    {
        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

        private readonly string folderPath;
        private readonly string filePath;
        private readonly string mapsDirectory;
        private readonly string templateDirectory;

        private readonly List<KeyAction> recordedActions = new();
        private readonly HashSet<Keys> pressedKeys = new();
        private readonly Stopwatch recordTimer = new();
        private readonly List<string> actions = new();

        private MonsterDetector? monsterDetector;
        private IKeyboardMouseEvents? globalHook;
        private bool isRecording = false;
        private volatile bool isCancelled = false;
        private Thread? workerThread;

        // Tích hợp từ Python source (maple_planet_auto) & Imitation Learning:
        private readonly CombatKitingEngine combatEngine = new();
        private readonly SafetyRadar safetyRadar = new();
        private readonly ImitationLearningEngine imitationEngine = new();
        private MapProfile currentMapProfile = MapProfilePresets.HaiTac;
        private string currentAiMapKey = "HaiTac";
        private string activePlaystyleName = "";
        private PlaystyleModel? activePlaystyleModel = null;
        private TwoPointLoopConfig twoPointConfig = TwoPointLoopConfig.Load();
        private bool isSubDialogOpen = false;
        private System.Windows.Forms.Timer? liveHudTimer;
        private volatile bool isClosingForm = false;
        private Thread? captchaWatchThread;

        public Form1()
        {
            InitializeComponent();
            folderPath = AppDomain.CurrentDomain.BaseDirectory;
            filePath = Path.Combine(folderPath, "output.json");
            mapsDirectory = Path.Combine(folderPath, "Maps");
            templateDirectory = Path.Combine(folderPath, "Templates");

            if (!Directory.Exists(mapsDirectory))
            {
                Directory.CreateDirectory(mapsDirectory);
            }
            if (!Directory.Exists(templateDirectory))
            {
                Directory.CreateDirectory(templateDirectory);
            }

            monsterDetector = new MonsterDetector(templateDirectory);

            // Kết nối sự kiện log từ Combat Engine, Imitation Engine và Safety Radar
            combatEngine.OnLog += msg => UpdateStatus(msg);
            imitationEngine.OnLog += msg => UpdateStatus(msg);
            safetyRadar.OnLog += msg => UpdateStatus(msg);

            this.Load += Form1_Load;
            this.FormClosing += Form1_FormClosing;
        }

        private void Form1_Load(object? sender, EventArgs e)
        {
            var profileList = new List<string>
            {
                "VongTron_2Diem",
                "HaiTac_Tang2_NhatDo",
                "AI_HocLoiChoi",
                "AI_ChayVong_DaTang",
                "AI_SanQuai_Kiting",
                "Theo_Map_Chon",
                "TuDong_TimQuai",
                "luadoc",
                "sung",
                "danhtay",
                "LenXuong"
            };
            comboBox1.DataSource = profileList;
            comboBox1.SelectedIndex = 0; // Mặc định: Vòng tròn 2 điểm (F7 = JUMP_UP, F8 = JUMP_DOWN)

            // Đăng ký hook phím toàn cục (F7/F8: Đánh dấu 2 điểm, F11: Record, F12: Auto)
            SetupGlobalHook();

            // Tải danh sách các file Map Macro, Map Profile AI, Bộ Lối Chơi & 2 Điểm vòng tròn
            LoadMapList();
            LoadAiMapProfileList("HaiTac");
            LoadLatestPlaystyleIfAny();

            twoPointConfig = TwoPointLoopConfig.Load();
            numT2Rounds.Value = Math.Clamp(twoPointConfig.Tier2Rounds, 1, 10);
            numAtkMin.Value = Math.Clamp(twoPointConfig.AttackMinHits, 1, 15);
            numAtkMax.Value = Math.Clamp(Math.Max(twoPointConfig.AttackMinHits, twoPointConfig.AttackMaxHits), 1, 15);
            RefreshTwoPointInfoLabel();

            // Hiển thị tọa độ Minimap LIVE mỗi 450ms khi đang chờ để bạn kiểm tra chấm vàng trước khi bấm F7/F8
            liveHudTimer = new System.Windows.Forms.Timer { Interval = 450 };
            liveHudTimer.Tick += (s, args) =>
            {
                if (!button1.Enabled || isSubDialogOpen || monsterDetector == null) return;
                if (monsterDetector.GetPlayerMinimapPercentage(out float lx, out float ly, out _))
                {
                    lblRadarHUD.Text = $"HUD LIVE: Minimap ({lx:F1}%, {ly:F1}%) ✅ | Đứng điểm nhảy lên bấm F7, điểm nhảy xuống bấm F8";
                }
                else
                {
                    lblRadarHUD.Text = "HUD LIVE: Chưa thấy chấm vàng Minimap (hãy mở cửa sổ game ở góc trên-trái)";
                }
            };
            liveHudTimer.Start();

            // Luồng nền chuyên canh bảng Captcha "Prepare Transparent Shape Search" góc dưới-phải (mỗi 380ms, 0% lag bot!)
            StartCaptchaWatcher();

            if (!IsAdministrator())
            {
                UpdateStatus("⚠️ Chú ý: Hãy chạy tool bằng 'Run as Administrator' để bắt được phím trong game!");
            }
            else
            {
                UpdateStatus("Sẵn sàng! Vào game bấm [F7] đánh dấu điểm JUMP_UP, [F8] điểm JUMP_DOWN rồi bấm [F12] để chạy!");
            }
        }

        private void LoadAiMapProfileList(string? selectKey = null)
        {
            cboAiMap.Items.Clear();
            var names = MapProfileManager.ListProfileNames();
            foreach (var name in names)
            {
                cboAiMap.Items.Add(name);
            }

            if (!string.IsNullOrEmpty(selectKey) && cboAiMap.Items.Contains(selectKey))
            {
                cboAiMap.SelectedItem = selectKey;
            }
            else if (cboAiMap.Items.Count > 0)
            {
                cboAiMap.SelectedIndex = 0;
            }
        }

        private void cboAiMap_SelectedIndexChanged(object? sender, EventArgs e)
        {
            string? selectedKey = cboAiMap.SelectedItem?.ToString();
            if (string.IsNullOrEmpty(selectedKey)) return;

            currentAiMapKey = selectedKey;
            currentMapProfile = MapProfileManager.LoadProfile(selectedKey);
            if (monsterDetector != null)
            {
                monsterDetector.ActiveMinimapRoi = currentMapProfile.MinimapRoi;
            }
            UpdateRadarHUD($"HUD: Đã chọn [{currentMapProfile.Name}] ({currentMapProfile.Platforms.Count} bục, {currentMapProfile.LaddersAndRopes.Count} dây leo)");
        }

        private void btnCalibrateMap_Click(object? sender, EventArgs e)
        {
            if (monsterDetector == null) return;

            isSubDialogOpen = true;
            try
            {
                using var dlg = new MapCalibrationForm(monsterDetector, currentAiMapKey);
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    LoadAiMapProfileList(dlg.SelectedProfileKey);
                    UpdateStatus($"✅ Đã lưu và áp dụng Map Profile '{dlg.SelectedProfileKey}'!");
                }
            }
            finally
            {
                isSubDialogOpen = false;
            }
        }

        private void LoadLatestPlaystyleIfAny()
        {
            var names = PlaystyleManager.ListPlaystyleNames();
            if (names.Count > 0)
            {
                activePlaystyleName = names[0];
                activePlaystyleModel = PlaystyleManager.Load(activePlaystyleName);
            }
        }

        private void btnTrainPlaystyle_Click(object? sender, EventArgs e)
        {
            if (monsterDetector == null) return;

            string defaultName = string.IsNullOrEmpty(activePlaystyleName) ? $"{currentAiMapKey}_LoiChoi" : activePlaystyleName;
            string atk = txtAttackKey?.Text.Trim() ?? "w";

            isSubDialogOpen = true;
            try
            {
                using var dlg = new PlaystyleTrainerForm(monsterDetector, defaultName, atk);
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    activePlaystyleName = dlg.SelectedPlaystyleName;
                    activePlaystyleModel = PlaystyleManager.Load(activePlaystyleName);
                    comboBox1.SelectedItem = "AI_HocLoiChoi";
                    int cnt = activePlaystyleModel?.Samples.Count ?? 0;
                    UpdateRadarHUD($"HUD: [AI Học Lối Chơi] Đã nạp '{activePlaystyleName}' ({cnt} tình huống)");
                    UpdateStatus($"✅ Đã nạp bộ lối chơi '{activePlaystyleName}' ({cnt} mẫu)! Bấm Start (F12) để AI mô phỏng.");
                }
            }
            finally
            {
                isSubDialogOpen = false;
            }
        }

        private void RefreshTwoPointInfoLabel()
        {
            if (twoPointConfig.HasUpPoint || twoPointConfig.HasDownPoint)
            {
                string upStr = twoPointConfig.HasUpPoint ? $"({twoPointConfig.UpPointX:F1}%,{twoPointConfig.UpPointY:F1}%)" : "Chưa";
                string dnStr = twoPointConfig.HasDownPoint ? $"({twoPointConfig.DownPointX:F1}%,{twoPointConfig.DownPointY:F1}%)" : "Chưa";
                lblTwoPointInfo.Text = $"UP:{upStr} ↔ DN:{dnStr}";
            }
            else
            {
                lblTwoPointInfo.Text = "2 Điểm: Bấm F7 & F8 trong game";
            }
        }

        private void MarkTwoPointUp()
        {
            if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float xPct, out float yPct, out _))
            {
                twoPointConfig.UpPointX = (float)Math.Round(xPct, 1);
                twoPointConfig.UpPointY = (float)Math.Round(yPct, 1);
                twoPointConfig.HasUpPoint = true;
                twoPointConfig.Save();
                RefreshTwoPointInfoLabel();
                comboBox1.SelectedItem = "VongTron_2Diem";
                Task.Run(() => { try { Console.Beep(1200, 110); } catch { } });
                UpdateStatus($"📍 [F7] Đã lưu điểm JUMP_UP tại ({twoPointConfig.UpPointX:F1}%, {twoPointConfig.UpPointY:F1}%)! Chạy sang đầu kia bấm F8.");
            }
            else
            {
                UpdateStatus("⚠️ [F7] Chưa thấy chấm vàng Minimap! Hãy mở cửa sổ game ở góc trên-trái.");
            }
        }

        private void MarkTwoPointDown()
        {
            if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float xPct, out float yPct, out _))
            {
                twoPointConfig.DownPointX = (float)Math.Round(xPct, 1);
                twoPointConfig.DownPointY = (float)Math.Round(yPct, 1);
                twoPointConfig.HasDownPoint = true;
                twoPointConfig.Save();
                RefreshTwoPointInfoLabel();
                comboBox1.SelectedItem = "VongTron_2Diem";
                Task.Run(() => { try { Console.Beep(1550, 110); } catch { } });
                UpdateStatus($"📍 [F8] Đã lưu điểm JUMP_DOWN tại ({twoPointConfig.DownPointX:F1}%, {twoPointConfig.DownPointY:F1}%)! Bấm F12 để chạy vòng tròn!");
            }
            else
            {
                UpdateStatus("⚠️ [F8] Chưa thấy chấm vàng Minimap! Hãy mở cửa sổ game ở góc trên-trái.");
            }
        }

        private void btnMarkUp_Click(object? sender, EventArgs e) => MarkTwoPointUp();
        private void btnMarkDown_Click(object? sender, EventArgs e) => MarkTwoPointDown();

        private void numT2Rounds_ValueChanged(object? sender, EventArgs e)
        {
            twoPointConfig.Tier2Rounds = (int)numT2Rounds.Value;
            twoPointConfig.Save();
        }

        private void numAtkRange_ValueChanged(object? sender, EventArgs e)
        {
            int minH = (int)numAtkMin.Value;
            int maxH = (int)numAtkMax.Value;
            if (maxH < minH)
            {
                maxH = minH;
                numAtkMax.Value = maxH;
            }
            twoPointConfig.AttackMinHits = minH;
            twoPointConfig.AttackMaxHits = maxH;
            twoPointConfig.Save();
        }

        public void UpdateRadarHUD(string hudText)
        {
            if (this.IsDisposed || !this.IsHandleCreated) return;
            try
            {
                this.BeginInvoke((MethodInvoker)(() =>
                {
                    lblRadarHUD.Text = hudText;
                }));
            }
            catch { }
        }

        private static bool IsAdministrator()
        {
            using var identity = WindowsIdentity.GetCurrent();
            var principal = new WindowsPrincipal(identity);
            return principal.IsInRole(WindowsBuiltInRole.Administrator);
        }

        private void FocusGameWindow()
        {
            try
            {
                IntPtr hWnd = MonsterDetector.FindGameWindow();
                if (hWnd != IntPtr.Zero)
                {
                    ShowWindow(hWnd, 9); // SW_RESTORE
                    SetForegroundWindow(hWnd);
                }
            }
            catch { }
        }

        private void StartCaptchaWatcher()
        {
            captchaWatchThread = new Thread(() =>
            {
                while (!isClosingForm)
                {
                    try
                    {
                        bool enabled = false;
                        if (!this.IsDisposed && this.IsHandleCreated)
                        {
                            this.Invoke(() => enabled = chkCaptchaAlarm.Checked);
                        }

                        safetyRadar.CaptchaAlarmEnabled = enabled;

                        if (enabled && monsterDetector != null)
                        {
                            if (safetyRadar.CheckCaptchaBottomRight(monsterDetector, out string detail))
                            {
                                // Nếu bot đang chạy -> lập tức DỪNG bot để bạn có đủ 3 giây xử lý Captcha!
                                if (!isCancelled && !button1.Enabled)
                                {
                                    isCancelled = true;
                                }

                                if (!this.IsDisposed && this.IsHandleCreated)
                                {
                                    this.BeginInvoke(() =>
                                    {
                                        lblRadarHUD.ForeColor = Color.Red;
                                        lblRadarHUD.Text = $"🚨🚨 CẢNH BÁO CAPCHA! ({detail}) — HÃY GIẢI NGAY!!";
                                        lblStatus.ForeColor = Color.Red;
                                        lblStatus.Text = $"🚨 ĐÃ DỪNG BOT & HÚ CÒI: Phát hiện bảng Prepare Transparent Shape Search!";
                                    });
                                }
                            }
                        }
                    }
                    catch { }

                    Thread.Sleep(380);
                }
            })
            {
                IsBackground = true
            };
            captchaWatchThread.Start();
        }

        private void btnTestAlarm_Click(object? sender, EventArgs e)
        {
            safetyRadar.TriggerAlarm("🔊 Test còi báo động Captcha thành công!", forcePlay: true);
            UpdateStatus("🔊 Đang phát còi hú báo động Captcha thử nghiệm...");
        }

        private void Form1_FormClosing(object? sender, FormClosingEventArgs e)
        {
            isClosingForm = true;
            isCancelled = true;
            liveHudTimer?.Stop();
            liveHudTimer?.Dispose();
            if (globalHook != null)
            {
                globalHook.KeyDown -= OnGlobalKeyDown;
                globalHook.KeyUp -= OnGlobalKeyUp;
                globalHook.Dispose();
                globalHook = null;
            }
        }

        public void UpdateStatus(string message)
        {
            if (this.IsDisposed || !this.IsHandleCreated) return;
            try
            {
                this.BeginInvoke((MethodInvoker)(() =>
                {
                    lblStatus.Text = $"Trạng thái: {message}";
                }));
            }
            catch { }
        }

        private void btnTestArduino_Click(object? sender, EventArgs e)
        {
            string portName = textBox1.Text.Trim();
            if (string.IsNullOrEmpty(portName))
            {
                MessageBox.Show("Vui lòng nhập cổng COM trước!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string attackKey = txtAttackKey?.Text.Trim() ?? "w";
            if (string.IsNullOrEmpty(attackKey)) attackKey = "w";

            FocusGameWindow();
            UpdateStatus($"Đang test: Chờ 2.5s rồi Nhảy Phải -> Quay Trái -> Đánh [{attackKey}]...");

            Task.Run(() =>
            {
                try
                {
                    using var port = new SerialPort(portName, 9600) { DtrEnable = true, RtsEnable = true };
                    port.Open();
                    Thread.Sleep(2500); // Đợi Arduino khởi động lại

                    port.WriteLine("RELEASE_ALL");
                    Thread.Sleep(100);

                    // 1. Nhảy sang phải và chờ tiếp đất
                    port.WriteLine("JUMP_RIGHT"); // Nhảy sang phải (Arrow Right + e)
                    Thread.Sleep(800);            // Chờ nhân vật tiếp đất hoàn toàn

                    // 2. Quay sang trái
                    port.WriteLine("LEFT");       // Quay sang trái
                    Thread.Sleep(250);

                    // 3. Đánh phím kỹ năng 3 lần liên tục (gửi cả phím đơn lẫn giữ phím)
                    PerformAttack(port, new Random(), attackKey, 3);

                    port.WriteLine("RELEASE_ALL");

                    UpdateStatus($"Test hoàn tất! Đã gửi lệnh Nhảy và Đánh [{attackKey}].");
                    this.Invoke(() => MessageBox.Show(
                        $"Đã gửi lệnh test thành công:\n• Nhảy Phải -> Tiếp đất -> Quay Trái -> Đánh phím [{attackKey}] 3 lần.\n\nNếu nhân vật chưa đánh, hãy kiểm tra:\n1. Phím [{attackKey}] đã được gán kỹ năng trong game chưa?\n2. Nhân vật có đủ MP (Mana) không?\n3. Tắt Unikey/EVKey để tránh bị biến thành 'ư'!",
                        "Kết quả Test", MessageBoxButtons.OK, MessageBoxIcon.Information));
                }
                catch (Exception ex)
                {
                    UpdateStatus($"Lỗi Test Arduino: {ex.Message}");
                    this.Invoke(() => MessageBox.Show($"Lỗi kết nối Arduino: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error));
                }
            });
        }

        private void btnOpenTemplates_Click(object? sender, EventArgs e)
        {
            try
            {
                if (!Directory.Exists(templateDirectory))
                {
                    Directory.CreateDirectory(templateDirectory);
                }

                Process.Start(new ProcessStartInfo
                {
                    FileName = templateDirectory,
                    UseShellExecute = true
                });
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Không thể mở thư mục: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        #region Quản lý File Map

        private void LoadMapList(string? selectMapName = null)
        {
            cboMap.Items.Clear();

            if (!Directory.Exists(mapsDirectory)) return;

            var mapFiles = Directory.GetFiles(mapsDirectory, "*.json");
            foreach (var file in mapFiles)
            {
                string mapName = Path.GetFileNameWithoutExtension(file);
                cboMap.Items.Add(mapName);
            }

            if (cboMap.Items.Count > 0)
            {
                if (!string.IsNullOrEmpty(selectMapName) && cboMap.Items.Contains(selectMapName))
                {
                    cboMap.SelectedItem = selectMapName;
                }
                else
                {
                    cboMap.SelectedIndex = 0;
                }
            }
            else
            {
                if (File.Exists(filePath))
                {
                    LoadActionsFromJson(filePath);
                }
            }
        }

        private void cboMap_SelectedIndexChanged(object? sender, EventArgs e)
        {
            string? selectedMap = cboMap.SelectedItem?.ToString();
            if (string.IsNullOrEmpty(selectedMap)) return;

            string mapFilePath = Path.Combine(mapsDirectory, $"{selectedMap}.json");
            if (File.Exists(mapFilePath))
            {
                LoadActionsFromJson(mapFilePath);
                txtMapName.Text = selectedMap;
                comboBox1.SelectedItem = "Theo_Map_Chon";
                UpdateStatus($"Đã nạp map '{selectedMap}' ({recordedActions.Count} hành động).");
            }
        }

        private void btnSaveMap_Click(object? sender, EventArgs e)
        {
            string mapName = txtMapName.Text.Trim();
            if (string.IsNullOrEmpty(mapName))
            {
                MessageBox.Show("Vui lòng nhập tên Map vào ô bên cạnh trước khi lưu!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                txtMapName.Focus();
                return;
            }

            foreach (char c in Path.GetInvalidFileNameChars())
            {
                mapName = mapName.Replace(c, '_');
            }

            if (recordedActions.Count == 0)
            {
                MessageBox.Show("Chưa có hành động nào để lưu!\nHãy bấm 'Start Record' (hoặc F11) để ghi thao tác di chuyển/đánh quái trước.", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string targetPath = Path.Combine(mapsDirectory, $"{mapName}.json");
            ExportActionsToJson(targetPath);

            LoadMapList(mapName);

            MessageBox.Show($"Đã lưu bản ghi cho map '{mapName}' thành công!\nTừ giờ bạn có thể chọn map này trong danh sách bất kỳ lúc nào.", "Thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        private void btnDeleteMap_Click(object? sender, EventArgs e)
        {
            string? selectedMap = cboMap.SelectedItem?.ToString();
            if (string.IsNullOrEmpty(selectedMap))
            {
                MessageBox.Show("Vui lòng chọn map cần xóa trong danh sách!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            var confirm = MessageBox.Show($"Bạn có chắc chắn muốn xóa tệp map '{selectedMap}' không?", "Xác nhận xóa", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (confirm == DialogResult.Yes)
            {
                string targetPath = Path.Combine(mapsDirectory, $"{selectedMap}.json");
                try
                {
                    if (File.Exists(targetPath))
                    {
                        File.Delete(targetPath);
                    }

                    recordedActions.Clear();
                    RefreshDataGridView();
                    txtMapName.Clear();
                    LoadMapList();

                    MessageBox.Show($"Đã xóa map '{selectedMap}'!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
                catch (Exception ex)
                {
                    MessageBox.Show($"Lỗi khi xóa map: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
            }
        }

        #endregion

        #region Global Hook & Record Macro

        private void SetupGlobalHook()
        {
            try
            {
                globalHook = Hook.GlobalEvents();
                globalHook.KeyDown += OnGlobalKeyDown;
                globalHook.KeyUp += OnGlobalKeyUp;
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Không thể kích hoạt Global Hook: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private void OnGlobalKeyDown(object? sender, KeyEventArgs e)
        {
            if (!isSubDialogOpen && e.KeyCode == Keys.F7)
            {
                this.BeginInvoke((MethodInvoker)MarkTwoPointUp);
                e.Handled = true;
                return;
            }

            if (!isSubDialogOpen && e.KeyCode == Keys.F8)
            {
                this.BeginInvoke((MethodInvoker)MarkTwoPointDown);
                e.Handled = true;
                return;
            }

            if (e.KeyCode == Keys.F11)
            {
                this.Invoke((MethodInvoker)ToggleRecording);
                e.Handled = true;
                return;
            }

            if (e.KeyCode == Keys.F12)
            {
                this.Invoke((MethodInvoker)(() =>
                {
                    if (button1.Enabled) button1.PerformClick();
                    else if (button3.Enabled) button3.PerformClick();
                }));
                e.Handled = true;
                return;
            }

            if (!isRecording) return;

            // Bỏ qua các phím chuyển cửa sổ (Tab, Windows key)
            if (e.KeyCode == Keys.Tab || e.KeyCode == Keys.LWin || e.KeyCode == Keys.RWin) return;

            if (!pressedKeys.Add(e.KeyCode)) return;

            int delay = (int)recordTimer.ElapsedMilliseconds;
            recordTimer.Restart();

            // Với phím đầu tiên: không để khoảng chờ chết lúc chuyển cửa sổ
            if (recordedActions.Count == 0)
            {
                delay = 200;
            }
            else if (delay > 5000)
            {
                delay = 500;
            }

            var playerPos = monsterDetector?.GetPlayerMinimapPosition();
            string note = e.KeyCode switch
            {
                Keys.Up => "Leo thang / Lên bục",
                Keys.Down => "Nhảy tụt bục / Đi xuống",
                Keys.Left => "Di chuyển sang trái",
                Keys.Right => "Di chuyển sang phải",
                Keys.E => "Nhảy (Jump)",
                Keys.W => "Đánh quái (Skill W)",
                _ => "Thao tác phím"
            };

            var action = new KeyAction
            {
                Step = recordedActions.Count + 1,
                Key = e.KeyCode,
                IsKeyDown = true,
                DelayMs = delay,
                Command = ConvertKeyToCommand(e.KeyCode, isKeyDown: true),
                MapX = playerPos?.X,
                MapY = playerPos?.Y,
                Note = note
            };

            recordedActions.Add(action);
            string coordStr = (action.MapX.HasValue && action.MapY.HasValue) ? $"Tọa độ: ({action.MapX}, {action.MapY}) | " : "";
            UpdateStatus($"[Đang ghi] {coordStr}{note} [{action.Command}]");
        }

        private void OnGlobalKeyUp(object? sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.F11 || e.KeyCode == Keys.F12) return;
            if (!isRecording) return;
            if (e.KeyCode == Keys.Tab || e.KeyCode == Keys.LWin || e.KeyCode == Keys.RWin) return;

            pressedKeys.Remove(e.KeyCode);

            int delay = (int)recordTimer.ElapsedMilliseconds;
            recordTimer.Restart();

            if (delay > 5000) delay = 100;

            var playerPos = monsterDetector?.GetPlayerMinimapPosition();
            var action = new KeyAction
            {
                Step = recordedActions.Count + 1,
                Key = e.KeyCode,
                IsKeyDown = false,
                DelayMs = delay,
                Command = ConvertKeyToCommand(e.KeyCode, isKeyDown: false),
                MapX = playerPos?.X,
                MapY = playerPos?.Y,
                Note = "Thả phím"
            };

            recordedActions.Add(action);
            UpdateStatus($"[Đang ghi] Thả: {action.Command}");
        }

        private void button2_Click(object sender, EventArgs e)
        {
            ToggleRecording();
        }

        private void ToggleRecording()
        {
            if (!isRecording)
            {
                recordedActions.Clear();
                pressedKeys.Clear();
                recordTimer.Restart();
                isRecording = true;

                button2.Text = "Stop Record (F11)";
                button2.BackColor = Color.OrangeRed;
                button2.ForeColor = Color.White;

                UpdateStatus("Đang ghi nhận thao tác... Hãy vào game và thao tác di chuyển/đánh.");
            }
            else
            {
                isRecording = false;
                recordTimer.Stop();

                button2.Text = "Start Record (F11)";
                button2.UseVisualStyleBackColor = true;
                button2.ForeColor = SystemColors.ControlText;

                RefreshDataGridView();
                comboBox1.SelectedItem = "Theo_Map_Chon";

                UpdateStatus($"Đã ghi xong {recordedActions.Count} hành động. Hãy nhập tên map và nhấn 'Lưu Map'.");

                MessageBox.Show(
                    $"Đã ghi nhận thành công {recordedActions.Count} hành động!\n\n" +
                    $"• Nhập tên map vào ô 'Tên Map' rồi nhấn 'Lưu Map' để lưu thành tệp riêng.\n" +
                    $"• Hoặc bấm 'Start' (F12) để chạy thử ngay.",
                    "Ghi nhận thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        }

        private void RefreshDataGridView()
        {
            dataGridView1.DataSource = null;
            dataGridView1.DataSource = recordedActions.Select(a => new
            {
                STT = a.Step,
                Phim = a.Key.ToString(),
                TrangThai = a.IsKeyDown ? "Nhấn xuống" : "Thả ra",
                Delay_ms = a.DelayMs,
                ToaDo = (a.MapX.HasValue && a.MapY.HasValue) ? $"({a.MapX}, {a.MapY})" : "---",
                HanhDong = a.Note ?? "Di chuyển",
                LenhArduino = a.Command
            }).ToList();
        }

        private string ConvertKeyToCommand(Keys key, bool isKeyDown)
        {
            string suffix = isKeyDown ? "_DOWN" : "_UP";
            string baseName = key switch
            {
                Keys.Left => "LEFT",
                Keys.Right => "RIGHT",
                Keys.Up => "UP",
                Keys.Down => "DOWN",
                Keys.Space => "SPACE",
                Keys.Enter or Keys.Return => "ENTER",
                Keys.Escape => "ESC",
                Keys.Tab => "TAB",
                Keys.ShiftKey or Keys.LShiftKey or Keys.RShiftKey => "LSHIFT",
                Keys.ControlKey or Keys.LControlKey or Keys.RControlKey => "LCTRL",
                Keys.Menu or Keys.LMenu or Keys.RMenu => "LALT",
                >= Keys.F1 and <= Keys.F12 => key.ToString(),
                >= Keys.D0 and <= Keys.D9 => ((char)('0' + (key - Keys.D0))).ToString(),
                >= Keys.NumPad0 and <= Keys.NumPad9 => ((char)('0' + (key - Keys.NumPad0))).ToString(),
                >= Keys.A and <= Keys.Z => key.ToString(),
                _ => key.ToString().ToUpper()
            };

            return $"{baseName}{suffix}";
        }

        #endregion

        #region Chạy Tự Động (Auto Playback, OpenCV Monster Search & Anti-Bot)

        private void button1_Click(object sender, EventArgs e)
        {
            string portName = textBox1.Text.Trim();
            if (string.IsNullOrEmpty(portName))
            {
                MessageBox.Show("Vui lòng nhập cổng COM (ví dụ: COM3)!", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            if (!int.TryParse(domainUpDown1.Text, out int loopCount) || loopCount <= 0)
            {
                MessageBox.Show("Số lần lặp không hợp lệ!", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            if (!int.TryParse(Jump.Text, out int jumpCount) || jumpCount < 0)
            {
                MessageBox.Show("Số lần Jump không hợp lệ!", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string selectedProfile = comboBox1.SelectedItem?.ToString() ?? comboBox1.Text;
            if (string.IsNullOrEmpty(selectedProfile)) selectedProfile = "VongTron_2Diem";

            if (selectedProfile == "VongTron_2Diem" && (!twoPointConfig.HasUpPoint || !twoPointConfig.HasDownPoint))
            {
                var ans = MessageBox.Show(
                    "Bạn chưa đánh dấu đủ 2 điểm (F7 = Điểm JUMP_UP, F8 = Điểm JUMP_DOWN)!\n\n" +
                    "• Vào game đứng ở chỗ muốn JUMP_UP -> bấm F7\n" +
                    "• Chạy sang đầu kia muốn JUMP_DOWN -> bấm F8\n\n" +
                    "Bạn có muốn chạy tạm bằng tọa độ mặc định (25% ↔ 80%) không?",
                    "Chưa đánh dấu 2 điểm", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
                if (ans != DialogResult.Yes) return;
            }

            if (selectedProfile == "AI_HocLoiChoi")
            {
                if (activePlaystyleModel == null || activePlaystyleModel.Samples.Count < 5)
                {
                    LoadLatestPlaystyleIfAny();
                }

                if (activePlaystyleModel == null || activePlaystyleModel.Samples.Count < 5)
                {
                    MessageBox.Show(
                        "Chưa có dữ liệu lối chơi mẫu!\n\nHãy bấm nút '🧠 AI Học Lối Chơi' -> bấm F9 rồi vào game chơi tay thử 1-3 phút -> bấm F9 dừng & Lưu, sau đó bấm Start (F12) để AI tự mô phỏng lại!",
                        "Chưa có mẫu lối chơi", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
            }

            if ((selectedProfile == "Theo_Map_Chon" || selectedProfile == "BanGhi_Macro") && recordedActions.Count == 0)
            {
                // Tự động tìm nạp map nếu chưa tải
                string? selectedMap = cboMap.SelectedItem?.ToString();
                if (!string.IsNullOrEmpty(selectedMap))
                {
                    string mapFilePath = Path.Combine(mapsDirectory, $"{selectedMap}.json");
                    if (File.Exists(mapFilePath))
                    {
                        LoadActionsFromJson(mapFilePath);
                    }
                }
                else if (File.Exists(filePath))
                {
                    LoadActionsFromJson(filePath);
                }

                if (recordedActions.Count == 0)
                {
                    MessageBox.Show("Map này chưa có dữ liệu hành động!\nHãy chọn một map khác hoặc bấm 'Start Record' (F11) để ghi lại thao tác trước.", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
            }

            // Kích hoạt cửa sổ game lên trên cùng
            FocusGameWindow();

            button1.Enabled = false;
            button3.Enabled = true;
            isCancelled = false;
            lblRadarHUD.ForeColor = Color.DarkCyan;
            lblStatus.ForeColor = Color.DarkSlateBlue;

            workerThread = new Thread(() => Run(portName, selectedProfile, loopCount, jumpCount))
            {
                IsBackground = true
            };
            workerThread.Start();
        }

        private void Run(string portName, string profile, int loopCount, int jumpCount)
        {
            SerialPort? port = null;
            try
            {
                UpdateStatus($"Đang mở cổng {portName}...");
                port = new SerialPort(portName, 9600)
                {
                    DtrEnable = true,
                    RtsEnable = true
                };
                port.Open();

                port.DataReceived += (s, e) =>
                {
                    try
                    {
                        string received = ((SerialPort)s).ReadExisting().Trim();
                        if (!string.IsNullOrEmpty(received))
                        {
                            Console.WriteLine("Received: " + received);
                            UpdateStatus($"Arduino: {received}");
                        }
                    }
                    catch { }
                };

                // Đợi 2.5 giây để Arduino Leonardo/Micro hoàn tất khởi động lại sau khi mở kết nối Serial
                UpdateStatus("Chờ Arduino kết nối (2.5s)...");
                Thread.Sleep(2500);

                try
                {
                    port.DiscardInBuffer();
                    port.DiscardOutBuffer();
                }
                catch { }

                port.WriteLine("RELEASE_ALL");
                Thread.Sleep(100);

                // Đảm bảo cửa sổ game đang được focus trước khi bắt đầu gửi phím
                FocusGameWindow();
                Thread.Sleep(120);

                UpdateStatus($"Arduino đã kết nối! Đang chạy chế độ [{profile}]...");

                Random rand = new Random();

                // Đọc cấu hình các tính năng từ UI (Kiting, Buff, Captcha, Attack Key)
                bool kitingEnabled = true;
                bool autoBuff = true;
                string buffKey = "s";
                int buffInterval = 120;
                bool captchaAlarm = true;
                string atkKey = "w";
                int atkMinHits = 3;
                int atkMaxHits = 5;

                this.Invoke(() =>
                {
                    kitingEnabled = chkKiting.Checked;
                    autoBuff = chkAutoBuff.Checked;
                    buffKey = txtBuffKey.Text.Trim();
                    if (!int.TryParse(txtBuffInterval.Text.Trim(), out buffInterval) || buffInterval <= 0) buffInterval = 120;
                    captchaAlarm = chkCaptchaAlarm.Checked;
                    atkKey = txtAttackKey.Text.Trim();
                    if (string.IsNullOrEmpty(atkKey)) atkKey = "w";
                    atkMinHits = (int)numAtkMin.Value;
                    atkMaxHits = Math.Max(atkMinHits, (int)numAtkMax.Value);
                });

                combatEngine.AttackKey = atkKey;
                safetyRadar.AutoBuffEnabled = autoBuff;
                safetyRadar.BuffKeys = buffKey;
                safetyRadar.BuffIntervalSeconds = buffInterval;
                safetyRadar.CaptchaAlarmEnabled = captchaAlarm;

                if (profile == "VongTron_2Diem")
                {
                    // ========================================================
                    // CHẾ ĐỘ VÒNG TRÒN 2 ĐIỂM ĐÚNG YÊU CẦU:
                    // 1. Đầu tiên JUMP_LEFT sang TRÁI tới Điểm JUMP_UP (F7)
                    // 2. Tới Điểm JUMP_UP (F7) -> gửi JUMP_UP lên Tầng 2
                    // 3. Tiếp tục JUMP_RIGHT sang PHẢI (+ xả W x2) tới Điểm JUMP_DOWN (F8)
                    //    (nếu Lượt T2 > 1 thì quét thêm trên T2 rồi mới tới F8)
                    // 4. Tới Điểm JUMP_DOWN (F8) -> gửi JUMP_DOWN xuống Tầng 1
                    // 5. Lại JUMP_LEFT sang TRÁI nhặt sạch đồ về Điểm JUMP_UP (F7) -> Lặp lại mãi!
                    // ========================================================
                    string atkLower = string.IsNullOrWhiteSpace(atkKey) ? "w" : atkKey.Trim().ToLower();
                    float upX = twoPointConfig.UpPointX;
                    float downX = twoPointConfig.DownPointX;
                    int t2Rounds = Math.Max(1, twoPointConfig.Tier2Rounds);
                    int fallbackJumps = Math.Max(3, jumpCount);

                    bool useMinimapCoords = twoPointConfig.HasUpPoint && twoPointConfig.HasDownPoint && Math.Abs(upX - downX) >= 5.0f;
                    // Biên ngoài vùng đệm rộng 12% để không kích hoạt nhầm khi vừa chạm mốc F7/F8
                    float zoneMinX = Math.Max(0f, Math.Min(upX, downX) - 12.0f);
                    float zoneMaxX = Math.Min(100f, Math.Max(upX, downX) + 12.0f);

                    for (int cycle = 1; cycle <= loopCount; cycle++)
                    {
                        if (isCancelled) break;

                        safetyRadar.TryExecuteAutoBuff(port);

                        // Chỉ kích hoạt cứu ngoài vùng nếu nhân vật thật sự lạc xa khỏi khu [F7..F8] > 12%
                        if (useMinimapCoords)
                        {
                            CheckAndRecoverOutOfZone(port, zoneMinX, zoneMaxX, rand);
                        }

                        // ====================================================
                        // BƯỚC 1: JUMP_LEFT SANG TRÁI TỚI ĐÚNG ĐIỂM JUMP_UP (F7) + ĐÁNH THEO CẤU HÌNH (3-5 cái)
                        // ====================================================
                        if (useMinimapCoords)
                        {
                            MoveFastAndAttackToX(port, upX, atkLower, atkMinHits, atkMaxHits, tolerancePct: 1.8f, $"⬅️ Vòng {cycle}: Về điểm JUMP_UP ({upX:F0}%)", rand);
                        }
                        else
                        {
                            for (int s = 1; s <= fallbackJumps; s++)
                            {
                                if (isCancelled) break;
                                int hits = rand.Next(atkMinHits, atkMaxHits + 1);
                                UpdateRadarHUD($"HUD: [⬅️ Vòng {cycle}] JUMP_LEFT ({s}/{fallbackJumps}) + {atkLower}x{hits}...");
                                UpdateStatus($"⬅️ JUMP_LEFT {s}/{fallbackJumps} + {atkLower}x{hits}");
                                port.WriteLine("JUMP_LEFT");
                                Thread.Sleep(rand.Next(50, 75));
                                for (int h = 0; h < hits; h++)
                                {
                                    if (isCancelled) break;
                                    port.WriteLine(atkLower);
                                    Thread.Sleep(rand.Next(165, 195));
                                }
                            }
                        }

                        if (isCancelled) break;

                        // ====================================================
                        // BƯỚC 2: TỚI ĐÚNG ĐIỂM JUMP_UP (F7) -> NHẢY LÊN GỌN GÀNG, KHÔNG KHỰNG!
                        // ====================================================
                        float floorY = 50f;
                        bool hasFloorY = useMinimapCoords && monsterDetector != null &&
                            monsterDetector.GetPlayerMinimapPercentage(out _, out floorY, out _);

                        for (int upTry = 1; upTry <= 3; upTry++)
                        {
                            if (isCancelled) break;

                            // Nếu phát hiện vẫn chưa tới sát F7 hoặc bị quái đẩy lệch > 4.5% -> nhảy bù về đúng F7 ngay!
                            if (useMinimapCoords && monsterDetector != null &&
                                monsterDetector.GetPlayerMinimapPercentage(out float ax, out float ay, out _))
                            {
                                if (hasFloorY && (floorY - ay) >= 7.0f)
                                {
                                    break;
                                }

                                if (hasFloorY && ay > floorY) floorY = ay;

                                float adx = upX - ax;
                                if (Math.Abs(adx) > 4.5f)
                                {
                                    string fixJump = adx > 0 ? "JUMP_RIGHT" : "JUMP_LEFT";
                                    UpdateStatus($"🛡️ Chưa sát F7 (X={ax:F1}% -> {upX:F1}%) -> {fixJump} vào đúng điểm nhảy!");
                                    port.WriteLine(fixJump);
                                    Thread.Sleep(rand.Next(55, 80));
                                }
                            }

                            // Gửi JUMP_UP + 2 nhịp UP siêu tốc!
                            UpdateRadarHUD($"HUD: [⬆️ JUMP_UP] Điểm F7 ({upX:F1}%) -> Nhảy lên T2 (lần {upTry}/3)");
                            UpdateStatus($"⬆️ Tại F7 ({upX:F1}%) -> Gửi JUMP_UP lên tầng trên!");
                            port.WriteLine("JUMP_UP");
                            Thread.Sleep(60);

                            bool movedUp = !hasFloorY;
                            for (int u = 0; u < 2; u++)
                            {
                                if (isCancelled) break;
                                port.WriteLine("UP");
                                Thread.Sleep(30);

                                if (hasFloorY && monsterDetector != null &&
                                    monsterDetector.GetPlayerMinimapPercentage(out _, out float cy, out _) &&
                                    (floorY - cy) >= 7.0f)
                                {
                                    movedUp = true;
                                    break;
                                }
                            }

                            if (movedUp)
                            {
                                UpdateStatus("✅ Đã nhảy lên Tầng trên thành công!");
                                break;
                            }
                        }

                        if (isCancelled) break;

                        // ====================================================
                        // BƯỚC 3: DI CHUYỂN SANG PHẢI (+ XẢ W THEO CẤU HÌNH 3-5 CÁI) TỚI ĐIỂM JUMP_DOWN (F8)
                        // ====================================================
                        if (useMinimapCoords)
                        {
                            for (int r = 1; r < t2Rounds; r++)
                            {
                                if (isCancelled) break;
                                MoveFastAndAttackToX(port, downX, atkLower, atkMinHits, atkMaxHits, tolerancePct: 2.5f, $"➡️ T2 Lượt {r}/{t2Rounds} -> Phải", rand);
                                if (isCancelled) break;
                                MoveFastAndAttackToX(port, upX, atkLower, atkMinHits, atkMaxHits, tolerancePct: 2.5f, $"⬅️ T2 Lượt {r}/{t2Rounds} -> Trái", rand);
                            }

                            if (isCancelled) break;
                            MoveFastAndAttackToX(port, downX, atkLower, atkMinHits, atkMaxHits, tolerancePct: 2.5f, $"➡️ T2: Về điểm JUMP_DOWN ({downX:F0}%)", rand);
                        }
                        else
                        {
                            for (int r = 1; r <= t2Rounds; r++)
                            {
                                if (isCancelled) break;
                                for (int s = 1; s <= fallbackJumps; s++)
                                {
                                    if (isCancelled) break;
                                    int hits = rand.Next(atkMinHits, atkMaxHits + 1);
                                    UpdateRadarHUD($"HUD: [➡️ T2 Lượt {r}/{t2Rounds}] JUMP_RIGHT ({s}/{fallbackJumps}) + {atkLower}x{hits}...");
                                    UpdateStatus($"➡️ JUMP_RIGHT {s}/{fallbackJumps} + {atkLower}x{hits}");
                                    port.WriteLine("JUMP_RIGHT");
                                    Thread.Sleep(rand.Next(50, 75));
                                    for (int h = 0; h < hits; h++)
                                    {
                                        if (isCancelled) break;
                                        port.WriteLine(atkLower);
                                        Thread.Sleep(rand.Next(165, 195));
                                    }
                                }

                                if (r < t2Rounds)
                                {
                                    for (int s = 1; s <= fallbackJumps; s++)
                                    {
                                        if (isCancelled) break;
                                        int hits = rand.Next(atkMinHits, atkMaxHits + 1);
                                        UpdateRadarHUD($"HUD: [⬅️ T2 Lượt {r}/{t2Rounds}] JUMP_LEFT ({s}/{fallbackJumps}) + {atkLower}x{hits}...");
                                        port.WriteLine("JUMP_LEFT");
                                        Thread.Sleep(rand.Next(50, 75));
                                        for (int h = 0; h < hits; h++)
                                        {
                                            if (isCancelled) break;
                                            port.WriteLine(atkLower);
                                            Thread.Sleep(rand.Next(165, 195));
                                        }
                                    }
                                }
                            }
                        }

                        if (isCancelled) break;

                        // ====================================================
                        // BƯỚC 4: TỚI ĐIỂM BÊN KIA (F8) -> LUÔN GỬI JUMP_DOWN XUỐNG -> LẶP LẠI BƯỚC 1!
                        // ====================================================
                        float beforeDownY = 50f;
                        bool hasBeforeDownY = useMinimapCoords && monsterDetector != null &&
                            monsterDetector.GetPlayerMinimapPercentage(out _, out beforeDownY, out _);

                        UpdateRadarHUD($"HUD: [⬇️ JUMP_DOWN] Tại điểm F8 ({downX:F1}%) -> Đang gửi JUMP_DOWN!");
                        UpdateStatus($"⬇️ Tới điểm F8 -> Gửi JUMP_DOWN xuống Tầng dưới!");
                        port.WriteLine("JUMP_DOWN");
                        Thread.Sleep(rand.Next(165, 210));

                        if (hasBeforeDownY && beforeDownY < 85.0f && monsterDetector != null &&
                            monsterDetector.GetPlayerMinimapPercentage(out _, out float afterDownY, out _) &&
                            (afterDownY - beforeDownY) < 6.0f)
                        {
                            port.WriteLine("JUMP_DOWN");
                            Thread.Sleep(rand.Next(165, 210));
                        }
                    }
                }
                else if (profile == "HaiTac_Tang2_NhatDo")
                {
                    // ========================================================
                    // CHIẾN THUẬT TỐI ƯU MAP HẢI TẶC:
                    // 1. Đánh tốc độ cao ở Tầng 2 (xuyên xuống cả Tầng 1) liên tục ~1 phút
                    // 2. Cứ mỗi ~55-62 giây nhảy xuống Tầng 1 (JUMP_DOWN) quét sạch đồ rơi & meso
                    // 3. Tự tìm thang/dây leo lên lại Tầng 2 và lặp lại chu kỳ
                    // ========================================================
                    int sweepJumps = Math.Max(3, jumpCount);
                    int sweepDir = 0; // 0: Phải, 1: Trái
                    DateTime nextLootTime = DateTime.Now.AddSeconds(rand.Next(55, 63));
                    string atkLower = string.IsNullOrWhiteSpace(atkKey) ? "w" : atkKey.Trim().ToLower();

                    // Lấy biên an toàn Tầng 2 và Tầng 1 từ MapProfile (mặc định HaiTac)
                    var t2Plat = currentMapProfile.Platforms.FirstOrDefault(p => p.Tier == 2);
                    var t1Plat = currentMapProfile.Platforms.FirstOrDefault(p => p.Tier == 1);
                    float t2MinX = (t2Plat?.X1 ?? 10f) + 3.0f;
                    float t2MaxX = (t2Plat?.X2 ?? 90f) - 3.0f;
                    float t1MinX = (t1Plat?.X1 ?? 6f) + 2.5f;
                    float t1MaxX = (t1Plat?.X2 ?? 94f) - 2.5f;

                    for (int cycle = 1; cycle <= loopCount; cycle++)
                    {
                        if (isCancelled) break;

                        // Tự động Buff định kỳ nếu bật
                        safetyRadar.TryExecuteAutoBuff(port);

                        // ====================================================
                        // GIAI ĐOẠN 2 & 3: ĐẾN GIỜ (~1 PHÚT) -> XUỐNG TẦNG 1 NHẶT ĐỒ RỒI LÊN LẠI TẦNG 2!
                        // ====================================================
                        if (DateTime.Now >= nextLootTime)
                        {
                            UpdateRadarHUD($"HUD: [💰 NHẶT ĐỒ TẦNG 1] Chu kỳ #{cycle} - Đang nhảy xuống quét đồ...");
                            UpdateStatus("💰 Đã farm đủ ~1 phút ở Tầng 2 -> Nhảy xuống Tầng 1 (JUMP_DOWN) quét nhặt đồ!");

                            // 1. Nhảy tụt xuống Tầng 1
                            float preY = 55f;
                            bool hasMmPre = monsterDetector?.GetPlayerMinimapPercentage(out _, out preY, out _) ?? false;
                            port.WriteLine("JUMP_DOWN");
                            Thread.Sleep(rand.Next(420, 520));

                            // Nếu vẫn còn ở Tầng 2 -> gửi thêm 1 nhịp JUMP_DOWN nữa
                            if (hasMmPre && monsterDetector != null &&
                                monsterDetector.GetPlayerMinimapPercentage(out _, out float postY, out _) &&
                                postY - preY < 8f)
                            {
                                port.WriteLine("JUMP_DOWN");
                                Thread.Sleep(rand.Next(420, 520));
                            }

                            // 2. Quét sạch 1 lượt sang TRÁI hết sàn Tầng 1 để pet/nhân vật nhặt sạch đồ
                            UpdateRadarHUD("HUD: [💰 NHẶT ĐỒ TẦNG 1] Đang quét đồ sang TRÁI...");
                            int lootSteps = sweepJumps + 2;
                            for (int s = 1; s <= lootSteps; s++)
                            {
                                if (isCancelled) break;
                                if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float lx, out _, out _) && lx <= t1MinX)
                                {
                                    break;
                                }
                                port.WriteLine("JUMP_LEFT");
                                Thread.Sleep(rand.Next(190, 250));
                                port.WriteLine(atkLower);
                                Thread.Sleep(rand.Next(130, 165));
                            }

                            // 3. Quét sạch 1 lượt sang PHẢI hết sàn Tầng 1
                            UpdateRadarHUD("HUD: [💰 NHẶT ĐỒ TẦNG 1] Đang quét đồ sang PHẢI...");
                            for (int s = 1; s <= lootSteps + 1; s++)
                            {
                                if (isCancelled) break;
                                if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float rx, out _, out _) && rx >= t1MaxX)
                                {
                                    break;
                                }
                                port.WriteLine("JUMP_RIGHT");
                                Thread.Sleep(rand.Next(190, 250));
                                port.WriteLine(atkLower);
                                Thread.Sleep(rand.Next(130, 165));
                            }

                            if (isCancelled) break;

                            // 4. Leo/nhảy quay trở lại Tầng 2 tiếp tục farm!
                            UpdateRadarHUD("HUD: [🧗 LÊN LẠI TẦNG 2] Đang leo thang/dây quay lại bãi farm...");
                            UpdateStatus("🧗 Đã quét xong đồ ở Tầng 1 -> Đang quay lại Tầng 2...");
                            combatEngine.ReturnToTier2(port, currentMapProfile, monsterDetector, () => isCancelled);

                            // Đặt đồng hồ lần nhặt đồ tiếp theo sau ~55-62 giây
                            nextLootTime = DateTime.Now.AddSeconds(rand.Next(55, 63));
                            sweepDir = 1 - sweepDir;
                            continue;
                        }

                        // ====================================================
                        // GIAI ĐOẠN 1: FARM SIÊU TỐC TRÊN TẦNG 2 (ĐÁNH XUYÊN CẢ TẦNG 1)
                        // ====================================================
                        string jumpCmd = (sweepDir == 0) ? "JUMP_RIGHT" : "JUMP_LEFT";
                        string turnCmd = (sweepDir == 0) ? "RIGHT" : "LEFT";
                        string dirLabel = (sweepDir == 0) ? "PHẢI" : "TRÁI";

                        // Quay mặt chuẩn hướng và dọn quái đầu lượt
                        port.WriteLine(turnCmd);
                        Thread.Sleep(40);
                        port.WriteLine(atkLower);
                        Thread.Sleep(rand.Next(130, 165));

                        for (int step = 1; step <= sweepJumps; step++)
                        {
                            if (isCancelled) break;

                            int secLeft = Math.Max(0, (int)(nextLootTime - DateTime.Now).TotalSeconds);
                            float curX = 50f, curY = 55f;
                            bool hasMm = monsterDetector?.GetPlayerMinimapPercentage(out curX, out curY, out _) ?? false;

                            UpdateRadarHUD($"HUD: [🔥 Tầng 2 - Đánh xuyên T1] Quét {dirLabel} {step}/{sweepJumps} | Nhặt đồ sau: {secLeft}s | Pos: ({curX:F0}%, {curY:F0}%)");
                            UpdateStatus($"🔥 Tầng 2 ({dirLabel} {step}/{sweepJumps}): {jumpCmd} + {atkLower}x2 (nhặt đồ sau {secLeft}s)");

                            // Khóa biên an toàn trên Tầng 2 để không trượt chân rơi sớm
                            if (hasMm)
                            {
                                if (sweepDir == 0 && curX >= t2MaxX) break;
                                if (sweepDir == 1 && curX <= t2MinX) break;
                            }

                            // 1. Nhảy lướt nhanh -> Xả chiêu W theo đúng cấu hình số lần đánh (mặc định 3-5 phát!)
                            int t2Hits = rand.Next(atkMinHits, atkMaxHits + 1);
                            port.WriteLine(jumpCmd);
                            Thread.Sleep(rand.Next(175, 225));

                            for (int h = 0; h < t2Hits; h++)
                            {
                                if (isCancelled) break;
                                port.WriteLine(atkLower);
                                Thread.Sleep(rand.Next(125, 160));
                            }

                            // Nếu vừa đủ 1 phút giữa chừng -> ngắt sớm sang pha xuống nhặt đồ luôn
                            if (DateTime.Now >= nextLootTime) break;
                        }

                        // Đảo chiều quét qua lại trên Tầng 2
                        sweepDir = (sweepDir == 0) ? 1 : 0;
                    }
                }
                else if (profile == "AI_HocLoiChoi")
                {
                    // ========================================================
                    // AI MÔ PHỎNG LỐI CHƠI NGƯỜI THẬT (IMITATION LEARNING k-NN)
                    // ========================================================
                    var model = activePlaystyleModel ?? PlaystyleManager.Load(activePlaystyleName);
                    if (model == null || model.Samples.Count == 0)
                    {
                        UpdateStatus("⚠️ Không tìm thấy bộ dữ liệu lối chơi mẫu!");
                        return;
                    }

                    monsterDetector?.ReloadTemplates();
                    imitationEngine.ResetRuntimeState();
                    string modelAtkKey = string.IsNullOrWhiteSpace(atkKey) ? model.AttackKey : atkKey;

                    bool cachedHasMob = false;
                    float cachedMobDx = 0f, cachedMobDy = 0f;

                    for (int j = 1; j <= loopCount; j++)
                    {
                        if (isCancelled) break;

                        // 1. Kiểm tra Captcha (chỉ khi người dùng bật)
                        if (captchaAlarm && j % 5 == 0)
                        {
                            using (Bitmap screenBmp = monsterDetector?.CaptureScreen() ?? new Bitmap(1920, 1080))
                            using (Mat screenMat = MonsterDetector.BitmapToMat(screenBmp))
                            {
                                if (safetyRadar.CheckCaptcha(screenMat))
                                {
                                    port.WriteLine("RELEASE_ALL");
                                    UpdateStatus("⚠️ PHÁT HIỆN CAPTCHA -> DỪNG PHÍM & HÚ CÒI!");
                                    Thread.Sleep(1500);
                                    continue;
                                }
                            }
                        }

                        // 2. Micro-AFK & Auto Buff tự nhiên
                        if (safetyRadar.TryExecuteMicroAfk(port)) continue;
                        safetyRadar.TryExecuteAutoBuff(port);

                        // 3. Đọc Minimap siêu nhanh (~3ms), chỉ quét quái toàn màn hình mỗi 4 nhịp để không bị lag nhịp di chuyển!
                        float xPct = 50f, yPct = 50f;
                        monsterDetector?.GetPlayerMinimapPercentage(out xPct, out yPct, out _);

                        if (j == 1 || j % 4 == 0)
                        {
                            var mobPos = monsterDetector?.FindNearestMonster(out _);
                            int playerX = (monsterDetector?.LastGameRect.Width ?? 1920) / 2;
                            int playerY = (monsterDetector?.LastGameRect.Height ?? 1080) / 2;
                            cachedHasMob = mobPos.HasValue;
                            cachedMobDx = mobPos.HasValue ? (mobPos.Value.X - playerX) : 0f;
                            cachedMobDy = mobPos.HasValue ? (mobPos.Value.Y - playerY) : 0f;
                        }

                        // 4. AI chọn hành động theo quỹ đạo đã học + đồng bộ Minimap/Quái
                        var (predAction, holdMs, conf, isRecover) = imitationEngine.PredictAction(
                            model, xPct, yPct, cachedHasMob, cachedMobDx, cachedMobDy, kNeighbors: 7);

                        string mobTag = cachedHasMob ? $"Quái({cachedMobDx:+0;-0},{cachedMobDy:+0;-0})" : "Trống";
                        UpdateRadarHUD($"HUD: [AI: {model.Name}] Bước {imitationEngine.CurrentStepIndex}/{model.Samples.Count} | ({xPct:F1}%, {yPct:F1}%) | {mobTag} => {predAction}");
                        if (!isRecover)
                        {
                            UpdateStatus($"🧠 AI bước {imitationEngine.CurrentStepIndex}/{model.Samples.Count}: {predAction}");
                        }

                        // 5. Thực thi hành động tốc độ cao qua Arduino
                        imitationEngine.ExecutePredictedAction(port, predAction, holdMs, modelAtkKey, () => isCancelled);

                        Thread.Sleep(rand.Next(15, 35));
                    }
                }
                else if (profile == "AI_ChayVong_DaTang" || profile == "AI_ChayVong_2Tang" || profile == "AI_SanQuai_Kiting" || profile == "TuDong_TimQuai")
                {
                    // ========================================================
                    // BỘ NÃO AI SĂN QUÁI & KITING & LEO DÂY ĐA TẦNG (MAP HẢI TẶC / NẤM / TỰ GHI)
                    // ========================================================
                    monsterDetector?.ReloadTemplates();
                    if (monsterDetector != null)
                    {
                        monsterDetector.ActiveMinimapRoi = currentMapProfile.MinimapRoi;
                    }

                    int patrolStep = 0;
                    int patrolDirection = 0; // 0: Phải, 1: Trái
                    int noMonsterStep = 0;

                    for (int j = 1; j <= loopCount; j++)
                    {
                        if (isCancelled) break;

                        // 1. Chỉ quét Captcha nếu người dùng chủ động bật checkbox
                        if (captchaAlarm)
                        {
                            using (Bitmap screenBmp = monsterDetector?.CaptureScreen() ?? new Bitmap(1920, 1080))
                            using (Mat screenMat = MonsterDetector.BitmapToMat(screenBmp))
                            {
                                if (safetyRadar.CheckCaptcha(screenMat))
                                {
                                    port.WriteLine("RELEASE_ALL");
                                    UpdateStatus("⚠️ PHÁT HIỆN HỘP THOẠI/CAPTCHA -> DỪNG PHÍM VÀ HÚ CÒI BÁO ĐỘNG!");
                                    Thread.Sleep(1500);
                                    continue;
                                }
                            }
                        }

                        // 2. Kiểm tra và thực hiện Micro-AFK (nghỉ ngắn tự nhiên như người thật)
                        if (safetyRadar.TryExecuteMicroAfk(port))
                        {
                            continue;
                        }

                        // 3. Tự động Buff kỹ năng định kỳ (phím S, D, F1...)
                        safetyRadar.TryExecuteAutoBuff(port);

                        // 4. Định vị nhân vật trên Minimap & Bục an toàn
                        float xPct = 50f, yPct = 50f;
                        bool hasMm = monsterDetector?.GetPlayerMinimapPercentage(out xPct, out yPct, out _) ?? false;
                        var (safeMinX, safeMaxX, currentPlat) = currentMapProfile.GetSafeBounds(xPct, yPct);

                        int playerX = (monsterDetector?.LastGameRect.Width ?? 1920) / 2;
                        int playerY = (monsterDetector?.LastGameRect.Height ?? 1080) / 2;
                        int curTier = currentPlat?.Tier ?? combatEngine.CurrentTier;

                        UpdateRadarHUD($"HUD: [{currentPlat?.Name ?? $"Tầng {curTier}"}] Pos: ({xPct:F1}%, {yPct:F1}%) | SafeX: [{safeMinX:F0}% - {safeMaxX:F0}%]");

                        // 5. Quét tìm quái vật xung quanh
                        string info = string.Empty;
                        var monsterPos = monsterDetector?.FindNearestMonster(out info);

                        bool actedOnSameFloor = false;

                        if (monsterPos.HasValue)
                        {
                            if (kitingEnabled)
                            {
                                // Kích hoạt bộ điều khiển Kiting chuyên nghiệp từ maple_planet_auto
                                actedOnSameFloor = combatEngine.ExecuteCombatStep(port, monsterPos.Value, playerX, playerY, xPct, safeMinX, safeMaxX, info);
                            }
                            else
                            {
                                // Di chuyển trực tiếp và đánh thông thường
                                int dx = monsterPos.Value.X - playerX;
                                int dy = monsterPos.Value.Y - playerY;

                                if (Math.Abs(dy) <= 75)
                                {
                                    actedOnSameFloor = true;
                                    if (dx < -60)
                                    {
                                        port.WriteLine("JUMP_LEFT");
                                        Thread.Sleep(rand.Next(200, 280));
                                    }
                                    else if (dx > 60)
                                    {
                                        port.WriteLine("JUMP_RIGHT");
                                        Thread.Sleep(rand.Next(200, 280));
                                    }

                                    string dir = dx >= 0 ? "RIGHT" : "LEFT";
                                    port.WriteLine(dir);
                                    Thread.Sleep(45);
                                    combatEngine.BurstAttack(port, atkKey, 3);
                                }
                            }
                        }

                        if (actedOnSameFloor)
                        {
                            noMonsterStep = 0;
                        }
                        else
                        {
                            // ========================================================
                            // KHÔNG CÓ QUÁI CÙNG TẦNG -> TUẦN TRA HOẶC LEO DÂY ĐỔI TẦNG NGAY
                            // ========================================================
                            noMonsterStep++;
                            patrolStep++;

                            // Nếu đang ở chế độ Chạy Vòng Đa Tầng và tầng hiện tại đã sạch quái
                            if ((profile == "AI_ChayVong_DaTang" || profile == "AI_ChayVong_2Tang") && noMonsterStep >= 3)
                            {
                                noMonsterStep = 0;
                                UpdateStatus($"🔄 Tầng {curTier} đã sạch quái -> Thực hiện trèo dây/chuyển tầng tuần hoàn...");
                                combatEngine.ExecuteVerticalCycleTransition(
                                    port,
                                    currentMapProfile,
                                    xPct,
                                    yPct,
                                    monsterDetector,
                                    () => isCancelled);
                            }
                            else
                            {
                                // Tuần tra dọn đường trên bục an toàn
                                if (patrolStep % 3 == 0)
                                {
                                    patrolDirection = (patrolDirection == 0) ? 1 : 0;
                                }

                                // Không để nhân vật đi quá biên an toàn của bục
                                if (patrolDirection == 0 && xPct >= safeMaxX) patrolDirection = 1;
                                if (patrolDirection == 1 && xPct <= safeMinX) patrolDirection = 0;

                                string walkCmd = (patrolDirection == 0) ? "RIGHT" : "LEFT";
                                string jumpCmd = (patrolDirection == 0) ? "JUMP_RIGHT" : "JUMP_LEFT";

                                UpdateStatus($"Tìm quái: Nhảy tuần tra {jumpCmd} + Đánh [{atkKey}]...");
                                port.WriteLine(jumpCmd);
                                Thread.Sleep(rand.Next(200, 280));

                                combatEngine.BurstAttack(port, atkKey, 2);
                            }
                        }

                        Thread.Sleep(rand.Next(80, 160));
                    }
                }
                else if (profile == "Theo_Map_Chon" || profile == "BanGhi_Macro")
                {
                    // ========================================================
                    // PHÁT LẠI THEO MAP ĐÃ CHỌN KÈM CƠ CHẾ RANDOM CHỐNG BOT
                    // ========================================================
                    if (recordedActions.Count == 0)
                    {
                        string? selectedMap = cboMap.SelectedItem?.ToString();
                        if (!string.IsNullOrEmpty(selectedMap))
                        {
                            string mapFilePath = Path.Combine(mapsDirectory, $"{selectedMap}.json");
                            if (File.Exists(mapFilePath)) LoadActionsFromJson(mapFilePath);
                        }
                        else if (File.Exists(filePath))
                        {
                            LoadActionsFromJson(filePath);
                        }
                    }

                    for (int j = 1; j <= loopCount; j++)
                    {
                        if (isCancelled) break;

                        UpdateStatus($"Đang chạy vòng lặp {j}/{loopCount} ({recordedActions.Count} hành động)...");

                        // Kiểm tra Buff định kỳ nếu bật
                        safetyRadar.TryExecuteAutoBuff(port);

                        foreach (var action in recordedActions)
                        {
                            if (isCancelled) break;

                            double jitterRatio = 1.0 + (rand.NextDouble() * 0.3 - 0.15); // Dao động ±15%
                            int randomizedDelay = Math.Max(15, (int)(action.DelayMs * jitterRatio));
                            Thread.Sleep(randomizedDelay);

                            port.WriteLine(action.Command);
                            UpdateStatus($"Vòng {j}: {action.Command} (delay {randomizedDelay}ms)");
                        }

                        // Nghỉ ngẫu nhiên giữa các chu kỳ
                        if (rand.Next(0, 100) < 30)
                        {
                            int pauseTime = rand.Next(400, 1000);
                            Thread.Sleep(pauseTime);
                        }
                        else
                        {
                            Thread.Sleep(rand.Next(150, 300));
                        }
                    }
                }
                else
                {
                    // ========================================================
                    // CÁC PROFILE COMBO CỐ ĐỊNH (luadoc, sung, danhtay, LenXuong)
                    // ========================================================
                    int jumpDirection = 0;
                    int sCounter = 0;

                    for (int j = 1; j <= loopCount; j++)
                    {
                        if (isCancelled) break;

                        var (combo, minDelay, maxDelay) = GenerateCombo(profile, jumpCount, ref jumpDirection, ref sCounter, rand);

                        foreach (var key in combo)
                        {
                            if (isCancelled) break;

                            int delay = rand.Next(minDelay, maxDelay + 1);
                            Thread.Sleep(delay);

                            port.WriteLine(key);
                            UpdateStatus($"Combo: {key}");

                            if (key is "A" or "S" or "D" or "F" or "s")
                            {
                                Thread.Sleep(1000);
                            }

                            actions.Add(key);
                        }

                        Thread.Sleep(profile == "LenXuong" ? 200 : 100);
                    }
                }

                if (!isCancelled)
                {
                    UpdateStatus("Hoàn thành chu kỳ!");
                    this.Invoke(() => MessageBox.Show("Hoàn thành chu kỳ tự đánh quái!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Information));
                }
            }
            catch (Exception ex)
            {
                if (!isCancelled)
                {
                    UpdateStatus($"Lỗi: {ex.Message}");
                    this.Invoke(() => MessageBox.Show($"Lỗi kết nối hoặc thực thi: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error));
                }
            }
            finally
            {
                try
                {
                    if (port != null && port.IsOpen)
                    {
                        port.WriteLine("RELEASE_ALL");
                        Thread.Sleep(50);
                        port.Close();
                    }
                }
                catch { }

                this.Invoke(() =>
                {
                    button1.Enabled = true;
                    button3.Enabled = false;
                });
            }
        }

        private (List<string> Combo, int MinDelay, int MaxDelay) GenerateCombo(
            string profile, int jumpCount, ref int jumpDirection, ref int sCounter, Random rand)
        {
            List<string> combo = new();
            int minDelay = 200, maxDelay = 400;

            switch (profile)
            {
                case "luadoc":
                    {
                        minDelay = 200;
                        maxDelay = 400;
                        string jumpCmd = (jumpDirection % 2 == 1) ? "JUMP_RIGHT" : "JUMP_LEFT";
                        jumpDirection++;

                        for (int i = 0; i < jumpCount; i++)
                        {
                            combo.Add(jumpCmd);
                            combo.Add("w");
                            combo.Add("w");
                            combo.Add("w");
                        }

                        sCounter++;
                        // if (sCounter >= 10)
                        // {
                        //     combo.AddRange(new[] { "S", "A", "D", "F" });
                        //     sCounter = 0;
                        // }
                        break;
                    }

                case "LenXuong":
                    {
                        minDelay = 300;
                        maxDelay = 500;
                        int wCount = rand.Next(2, 4);

                        for (int i = 0; i < jumpCount; i++)
                        {
                            combo.Add("LEFT");
                            for (int j = 0; j < wCount; j++) combo.Add("w");

                            combo.Add("RIGHT");
                            for (int j = 0; j < wCount; j++) combo.Add("w");

                            combo.Add((jumpDirection % 2 == 1) ? "JUMP_DOWN" : "JUMP_UP");
                            jumpDirection++;
                        }

                        sCounter++;
                        if (sCounter >= 15)
                        {
                            combo.AddRange(new[] { "S", "A", "D", "F" });
                            sCounter = 0;
                        }
                        break;
                    }

                case "danhtay":
                    {
                        minDelay = 250;
                        maxDelay = 350;
                        int wCount = 2;

                        string jumpCmd = (jumpDirection % 2 == 1) ? "JUMP_RIGHT" : "JUMP_LEFT";
                        jumpDirection++;
                        combo.Add(jumpCmd);

                        sCounter++;
                        if (sCounter >= 5)
                        {
                            combo.AddRange(new[] { "s", "A", "D" });
                            sCounter = 0;
                        }

                        for (int i = 0; i < wCount; i++) combo.Add("w");
                        break;
                    }

                default: // "sung"
                    {
                        minDelay = 500;
                        maxDelay = 700;
                        int actualJumps = rand.Next(3, 5);
                        int wCount = rand.Next(8, 13);
                        int qCount = rand.Next(4, 7);

                        string jumpCmd = (jumpDirection % 2 == 1) ? "JUMP_RIGHT" : "JUMP_LEFT";
                        jumpDirection++;

                        for (int i = 0; i < actualJumps; i++)
                        {
                            combo.Add(jumpCmd);
                        }

                        for (int i = 0; i < wCount; i++) combo.Add("w");
                        for (int i = 0; i < qCount; i++) combo.Add("q");

                        sCounter++;
                        if (sCounter >= 3)
                        {
                            combo.AddRange(new[] { "S", "A", "D" });
                            sCounter = 0;
                        }
                        break;
                    }
            }

            combo = combo.OrderBy(_ => rand.Next()).ToList();
            return (combo, minDelay, maxDelay);
        }

        /// <summary>
        /// Kiểm tra nếu nhân vật bị đi ra ngoài khu vực [zoneMinX .. zoneMaxX] của 2 điểm F7/F8:
        /// Tự động lướt 5 lần sang TRÁI rồi 3 lần sang PHẢI để quay về lại vị trí khu vực ban đầu!
        /// </summary>
        private bool CheckAndRecoverOutOfZone(SerialPort port, float zoneMinX, float zoneMaxX, Random rand)
        {
            if (monsterDetector == null || isCancelled) return false;
            if (!monsterDetector.GetPlayerMinimapPercentage(out float curX, out float curY, out _)) return false;

            if (curX < zoneMinX || curX > zoneMaxX)
            {
                UpdateRadarHUD($"HUD: [🧭 NGOÀI VÙNG] X={curX:F1}% ngoài [{zoneMinX:F0}%..{zoneMaxX:F0}%] -> Lướt TRÁI x5!");
                UpdateStatus($"🧭 Ra khỏi vùng (X={curX:F1}%) -> Lướt 5 lần sang TRÁI quay về khu vực...");

                for (int i = 1; i <= 5; i++)
                {
                    if (isCancelled) return true;
                    UpdateStatus($"🧭 Về vùng: Lướt TRÁI {i}/5 (JUMP_LEFT)...");
                    port.WriteLine("JUMP_LEFT");
                    Thread.Sleep(rand.Next(65, 90));
                }

                UpdateStatus("✅ Đã lướt 5 lần sang TRÁI quay về khu vực ban đầu!");
                return true;
            }

            return false;
        }

        /// <summary>
        /// Di chuyển 1 chiều siêu nhanh tới ĐÚNG mốc targetX (% Minimap):
        /// - Lọc nhiễu Minimap (bỏ qua 1 khung hình nhảy tọa độ ảo > 24% và xác nhận lại 2 lần trước khi dừng)
        ///   để KHÔNG BAO GIỜ dừng non hoặc JUMP_UP giữa đường!
        /// - Chỉ dừng khi nhân vật thật sự đã chạm hoặc vừa qua targetX (±tolerancePct).
        /// </summary>
        private bool MoveFastAndAttackToX(
            SerialPort port,
            float targetX,
            string atkLower,
            int minHitsPerJump,
            int maxHitsPerJump,
            float tolerancePct,
            string phaseLabel,
            Random rand)
        {
            float lastX = -1f;
            int noProgressCount = 0;
            bool? goingRight = null;

            for (int step = 1; step <= 40; step++)
            {
                if (isCancelled) return false;

                float curX = 50f, curY = 50f;
                bool hasMm = monsterDetector?.GetPlayerMinimapPercentage(out curX, out curY, out _) ?? false;
                if (!hasMm)
                {
                    Thread.Sleep(55);
                    continue;
                }

                // Lọc nhiễu 1 khung hình: nếu chấm vàng đột ngột nhảy vọt > 24% trong 1 bước -> đọc lại kiểm chứng ngay!
                if (lastX >= 0 && Math.Abs(curX - lastX) > 24.0f)
                {
                    Thread.Sleep(35);
                    if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float verifyX, out float verifyY, out _))
                    {
                        curX = verifyX;
                        curY = verifyY;
                    }
                }

                float dx = targetX - curX;
                UpdateRadarHUD($"HUD: [{phaseLabel}] X={curX:F1}% -> Mốc {targetX:F1}% (còn {dx:+0.0;-0.0}%) | Y={curY:F1}%");

                // Chốt hướng đi ban đầu
                if (goingRight == null)
                {
                    goingRight = dx > 0;
                }

                bool reached = Math.Abs(dx) <= tolerancePct ||
                               (goingRight.Value && dx <= tolerancePct) ||
                               (!goingRight.Value && dx >= -tolerancePct);

                if (reached)
                {
                    // Đọc xác nhận thêm 1 khung hình sau 20ms để chắc chắn 100% đã tới đúng mốc (không phải nhiễu!)
                    Thread.Sleep(20);
                    if (monsterDetector != null && monsterDetector.GetPlayerMinimapPercentage(out float c2x, out _, out _))
                    {
                        float dx2 = targetX - c2x;
                        bool confirmed = Math.Abs(dx2) <= tolerancePct + 1.0f ||
                                         (goingRight.Value && dx2 <= tolerancePct + 1.0f) ||
                                         (!goingRight.Value && dx2 >= -(tolerancePct + 1.0f));
                        if (confirmed) return true;
                        curX = c2x;
                        dx = dx2;
                    }
                    else
                    {
                        return true;
                    }
                }

                // Chống kẹt tường thật sự: chỉ dừng nếu 6 cú JUMP liên tiếp X không hề đổi (< 0.5%)
                if (lastX >= 0 && Math.Abs(curX - lastX) < 0.5f)
                {
                    noProgressCount++;
                    if (noProgressCount >= 6)
                    {
                        return true;
                    }
                }
                else
                {
                    noProgressCount = 0;
                    lastX = curX;
                }

                string dir = goingRight.Value ? "RIGHT" : "LEFT";
                int hitsThisJump = rand.Next(Math.Max(0, minHitsPerJump), Math.Max(minHitsPerJump, maxHitsPerJump) + 1);

                // Arduino jumpWithKey đã tự giữ 120ms -> chỉ chờ thêm 45-70ms là xả W siêu tốc!
                // Giữa các nhịp đánh W giữ 165-195ms (+30ms Arduino = ~205ms/phát) vừa nhanh vừa đủ ra skill không bị nuốt!
                UpdateStatus($"{phaseLabel}: JUMP_{dir} + {atkLower}x{hitsThisJump} (X={curX:F1}% -> {targetX:F1}%)");
                port.WriteLine($"JUMP_{dir}");
                Thread.Sleep(rand.Next(45, 70));

                for (int h = 0; h < hitsThisJump; h++)
                {
                    if (isCancelled) return false;
                    port.WriteLine(atkLower);
                    Thread.Sleep(h == hitsThisJump - 1 ? rand.Next(180, 210) : rand.Next(160, 190));
                }
            }

            return true;
        }

        private void PerformAttack(SerialPort port, Random rand, string key = "w", int hitCount = 3)
        {
            if (string.IsNullOrEmpty(key)) key = "w";
            string keyLower = key.ToLower();

            for (int a = 0; a < hitCount; a++)
            {
                if (isCancelled) break;
                port.WriteLine(keyLower);
                Thread.Sleep(rand.Next(135, 185));
            }
        }

        private void button3_Click(object sender, EventArgs e)
        {
            isCancelled = true;
            button3.Enabled = false;
            UpdateStatus("Đã yêu cầu dừng bot.");
        }

        private void button4_Click(object sender, EventArgs e)
        {
            ExportActionsToJson(filePath);
            MessageBox.Show($"Đã xuất dữ liệu ra file:\n{filePath}", "Thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        public void ExportActionsToJson(string targetFilePath)
        {
            try
            {
                if (recordedActions.Count == 0) return;

                string json = JsonConvert.SerializeObject(recordedActions, Formatting.Indented);
                File.WriteAllText(targetFilePath, json);
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Lỗi lưu tệp: {ex.Message}", "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        public void LoadActionsFromJson(string targetFilePath)
        {
            try
            {
                if (!File.Exists(targetFilePath)) return;

                string json = File.ReadAllText(targetFilePath);
                var loaded = JsonConvert.DeserializeObject<List<KeyAction>>(json);
                if (loaded != null)
                {
                    recordedActions.Clear();
                    recordedActions.AddRange(loaded);
                    RefreshDataGridView();
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Không thể tải file JSON: {ex.Message}");
            }
        }

        #endregion

        private void textBox1_TextChanged(object sender, EventArgs e) { }
        private void label2_Click(object sender, EventArgs e) { }
    }
}
