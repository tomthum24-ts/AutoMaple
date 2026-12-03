using Gma.System.MouseKeyHook;
using Newtonsoft.Json;

namespace AutoGame
{
    public class MapCalibrationForm : Form
    {
        private readonly MonsterDetector detector;
        private readonly System.Windows.Forms.Timer pollTimer;
        private IKeyboardMouseEvents? globalHook;

        private MapProfile workingProfile;
        public string SelectedProfileKey { get; private set; }

        // Tọa độ thời gian thực mới nhất
        private float liveX = 50f;
        private float liveY = 50f;
        private bool liveDetected = false;

        // Điểm tạm khi đang đánh dấu cặp (Trái-Phải bục, Chân-Đỉnh dây)
        private (float X, float Y)? pendingPlatLeft = null;
        private (float X, float Y, int FromTier)? pendingLadderBottom = null;

        // Chế độ Tự Học Map (Auto-Learn khi người chơi tự di chuyển quanh map)
        private readonly MapAutoLearner autoLearner = new();
        private bool isAutoLearning = false;
        private DateTime lastLivePreviewRebuild = DateTime.MinValue;
        private volatile bool keyUpHeld = false;
        private volatile bool keyDownHeld = false;
        private volatile bool keyLeftHeld = false;
        private volatile bool keyRightHeld = false;

        // Controls
        private ComboBox cboPreset = null!;
        private TextBox txtProfileKey = null!;
        private TextBox txtDisplayName = null!;
        private Label lblLiveCoord = null!;
        private Label lblPendingHint = null!;
        private Button btnAutoLearn = null!;
        private Label lblAutoLearnInfo = null!;
        private NumericUpDown numTier = null!;
        private ComboBox cboExitSide = null!;
        private CheckBox chkPreferClimbDown = null!;
        private DataGridView dgvPlatforms = null!;
        private DataGridView dgvLadders = null!;

        public MapCalibrationForm(MonsterDetector detector, string initialProfileKey)
        {
            this.detector = detector;
            this.SelectedProfileKey = string.IsNullOrWhiteSpace(initialProfileKey) ? "HaiTac" : initialProfileKey;
            this.workingProfile = CloneProfile(MapProfileManager.LoadProfile(this.SelectedProfileKey));

            InitializeUI();
            LoadProfileList();
            RefreshGrids();

            pollTimer = new System.Windows.Forms.Timer { Interval = 140 };
            pollTimer.Tick += PollTimer_Tick;
            pollTimer.Start();

            SetupHotkeys();
            this.FormClosing += MapCalibrationForm_FormClosing;
        }

        private static MapProfile CloneProfile(MapProfile src)
        {
            string json = JsonConvert.SerializeObject(src);
            return JsonConvert.DeserializeObject<MapProfile>(json) ?? new MapProfile();
        }

        private void InitializeUI()
        {
            this.Text = "🤖 Tự Học Map & Ghi Tọa Độ (Bấm F10 rồi chạy quanh map để tự động ghi!)";
            this.Size = new Size(860, 668);
            this.StartPosition = FormStartPosition.CenterParent;
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.TopMost = true;

            // --- Hàng 1: Chọn & đặt tên Map Profile ---
            var lblSelect = new Label { Text = "Profile sẵn có:", Location = new Point(12, 16), AutoSize = true, Font = new Font("Segoe UI", 9F, FontStyle.Bold) };
            cboPreset = new ComboBox { Location = new Point(108, 12), Size = new Size(155, 24), DropDownStyle = ComboBoxStyle.DropDownList };
            cboPreset.SelectedIndexChanged += (s, e) =>
            {
                string? key = cboPreset.SelectedItem?.ToString();
                if (!string.IsNullOrEmpty(key))
                {
                    SelectedProfileKey = key;
                    workingProfile = CloneProfile(MapProfileManager.LoadProfile(key));
                    txtProfileKey.Text = key;
                    txtDisplayName.Text = workingProfile.Name;
                    pendingPlatLeft = null;
                    pendingLadderBottom = null;
                    lblPendingHint.Text = "Sẵn sàng ghi tọa độ mới bằng F5-F9 ngay khi đang ở trong game.";
                    RefreshGrids();
                }
            };

            var lblKey = new Label { Text = "Tên file lưu:", Location = new Point(275, 16), AutoSize = true };
            txtProfileKey = new TextBox { Location = new Point(352, 12), Size = new Size(135, 24), Text = SelectedProfileKey };

            var lblName = new Label { Text = "Mô tả:", Location = new Point(496, 16), AutoSize = true };
            txtDisplayName = new TextBox { Location = new Point(542, 12), Size = new Size(185, 24), Text = workingProfile.Name };

            var btnNewBlank = new Button { Text = "➕ Map trống", Location = new Point(736, 11), Size = new Size(96, 26) };
            btnNewBlank.Click += (s, e) =>
            {
                workingProfile = new MapProfile { Name = "Map Mới Tự Ghi", FarmMode = "VERTICAL_CYCLE" };
                txtProfileKey.Text = "MapMoi";
                txtDisplayName.Text = workingProfile.Name;
                pendingPlatLeft = null;
                pendingLadderBottom = null;
                RefreshGrids();
            };

            // --- Hàng 2: Live Minimap Coordinate Banner ---
            var pnlLive = new Panel
            {
                Location = new Point(12, 46),
                Size = new Size(820, 58),
                BackColor = Color.FromArgb(20, 32, 52),
                BorderStyle = BorderStyle.FixedSingle
            };
            lblLiveCoord = new Label
            {
                Text = "📍 Đang quét chấm vàng Minimap...",
                ForeColor = Color.FromArgb(110, 231, 183),
                Font = new Font("Segoe UI", 11F, FontStyle.Bold),
                Location = new Point(12, 6),
                AutoSize = true
            };
            lblPendingHint = new Label
            {
                Text = "💡 Vào game chạy nhân vật rồi bấm phím tắt: [F5] Mép Trái | [F6] Mép Phải | [F7] Chân Dây | [F8] Đỉnh Dây | [F9] Điểm Nhảy Rơi",
                ForeColor = Color.FromArgb(253, 224, 71),
                Font = new Font("Segoe UI", 8.5F, FontStyle.Regular),
                Location = new Point(12, 32),
                AutoSize = true
            };
            pnlLive.Controls.Add(lblLiveCoord);
            pnlLive.Controls.Add(lblPendingHint);

            // --- Hàng 2b: KHỐI TỰ HỌC MAP TỰ ĐỘNG (F10) ---
            var pnlAutoLearn = new Panel
            {
                Location = new Point(12, 110),
                Size = new Size(820, 44),
                BackColor = Color.FromArgb(236, 253, 245),
                BorderStyle = BorderStyle.FixedSingle
            };
            btnAutoLearn = new Button
            {
                Text = "🤖 BẮT ĐẦU TỰ HỌC MAP (F10)",
                Location = new Point(8, 6),
                Size = new Size(240, 30),
                BackColor = Color.SeaGreen,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9F, FontStyle.Bold),
                FlatStyle = FlatStyle.Flat
            };
            btnAutoLearn.Click += (s, e) => ToggleAutoLearn();

            lblAutoLearnInfo = new Label
            {
                Text = "Bấm F10 rồi đi hết các tầng + leo thử từng dây/thang + nhảy rơi (20-40 giây), sau đó bấm F10 lần nữa để máy tự tổng hợp Map!",
                ForeColor = Color.DarkSlateGray,
                Font = new Font("Segoe UI", 8.5F, FontStyle.Bold),
                Location = new Point(256, 13),
                AutoSize = true
            };
            pnlAutoLearn.Controls.Add(btnAutoLearn);
            pnlAutoLearn.Controls.Add(lblAutoLearnInfo);

            // --- Hàng 3: Tùy chọn Tầng & Cách leo ---
            var lblTier = new Label { Text = "Đang ghi cho Tầng:", Location = new Point(12, 166), AutoSize = true, Font = new Font("Segoe UI", 9F, FontStyle.Bold) };
            numTier = new NumericUpDown { Location = new Point(132, 163), Size = new Size(55, 24), Minimum = 1, Maximum = 8, Value = 1 };

            var lblExit = new Label { Text = "Hướng bung đỉnh dây:", Location = new Point(205, 166), AutoSize = true };
            cboExitSide = new ComboBox { Location = new Point(338, 163), Size = new Size(85, 24), DropDownStyle = ComboBoxStyle.DropDownList };
            cboExitSide.Items.AddRange(new object[] { "NONE", "LEFT", "RIGHT" });
            cboExitSide.SelectedIndex = 0;

            chkPreferClimbDown = new CheckBox
            {
                Text = "Ưu tiên TRÈO DÂY đi xuống (thay vì nhảy tụt JUMP_DOWN)",
                Location = new Point(445, 165),
                AutoSize = true,
                Checked = false
            };

            // --- Hàng 4: Nút ghi thủ công (tương ứng F5-F9) ---
            var btnF5 = new Button { Text = "F5: Mép TRÁI bục", Location = new Point(12, 196), Size = new Size(156, 30), BackColor = Color.AliceBlue };
            btnF5.Click += (s, e) => MarkPlatformLeft();

            var btnF6 = new Button { Text = "F6: Mép PHẢI bục", Location = new Point(176, 196), Size = new Size(156, 30), BackColor = Color.LightCyan };
            btnF6.Click += (s, e) => MarkPlatformRight();

            var btnF7 = new Button { Text = "F7: CHÂN Dây/Thang", Location = new Point(342, 196), Size = new Size(158, 30), BackColor = Color.LemonChiffon };
            btnF7.Click += (s, e) => MarkLadderBottom();

            var btnF8 = new Button { Text = "F8: ĐỈNH Dây/Thang", Location = new Point(508, 196), Size = new Size(158, 30), BackColor = Color.Moccasin };
            btnF8.Click += (s, e) => MarkLadderTop();

            var btnF9 = new Button { Text = "F9: Điểm Nhảy Rơi", Location = new Point(674, 196), Size = new Size(158, 30), BackColor = Color.MistyRose };
            btnF9.Click += (s, e) => MarkDropPoint();

            // --- Hàng 5: Bảng Bục đứng (Platforms) ---
            var lblPlatTitle = new Label { Text = "1. Danh sách Bục đứng (Platforms - Giới hạn tuần tra từng tầng):", Location = new Point(12, 236), AutoSize = true, Font = new Font("Segoe UI", 9F, FontStyle.Bold) };
            var btnDelPlat = new Button { Text = "🗑 Xóa bục chọn", Location = new Point(718, 232), Size = new Size(114, 24) };
            btnDelPlat.Click += (s, e) =>
            {
                if (dgvPlatforms.CurrentRow != null && dgvPlatforms.CurrentRow.Index >= 0 && dgvPlatforms.CurrentRow.Index < workingProfile.Platforms.Count)
                {
                    workingProfile.Platforms.RemoveAt(dgvPlatforms.CurrentRow.Index);
                    RefreshGrids();
                }
            };

            dgvPlatforms = new DataGridView
            {
                Location = new Point(12, 260),
                Size = new Size(820, 145),
                ReadOnly = true,
                AllowUserToAddRows = false,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill
            };

            // --- Hàng 6: Bảng Dây / Thang leo (LaddersAndRopes) ---
            var lblLadTitle = new Label { Text = "2. Danh sách Thang / Dây leo (Trèo Lên & Trèo Xuống):", Location = new Point(12, 415), AutoSize = true, Font = new Font("Segoe UI", 9F, FontStyle.Bold) };
            var btnDelLad = new Button { Text = "🗑 Xóa dây chọn", Location = new Point(718, 411), Size = new Size(114, 24) };
            btnDelLad.Click += (s, e) =>
            {
                if (dgvLadders.CurrentRow != null && dgvLadders.CurrentRow.Index >= 0 && dgvLadders.CurrentRow.Index < workingProfile.LaddersAndRopes.Count)
                {
                    workingProfile.LaddersAndRopes.RemoveAt(dgvLadders.CurrentRow.Index);
                    RefreshGrids();
                }
            };

            dgvLadders = new DataGridView
            {
                Location = new Point(12, 439),
                Size = new Size(820, 138),
                ReadOnly = true,
                AllowUserToAddRows = false,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill
            };

            // --- Hàng 7: Nút Lưu & Đóng ---
            var btnSave = new Button
            {
                Text = "💾 LƯU MAP PROFILE & ÁP DỤNG NGAY",
                Location = new Point(525, 587),
                Size = new Size(215, 34),
                BackColor = Color.MediumSeaGreen,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9F, FontStyle.Bold)
            };
            btnSave.Click += BtnSave_Click;

            var btnClose = new Button
            {
                Text = "Đóng",
                Location = new Point(748, 587),
                Size = new Size(84, 34)
            };
            btnClose.Click += (s, e) => { this.DialogResult = DialogResult.Cancel; this.Close(); };

            var lblGuide = new Label
            {
                Text = "Mẹo: Dùng [F10] Tự Học nhanh nhất! Sau khi tổng hợp xong có thể xóa dòng thừa hoặc bấm Lưu ngay.",
                ForeColor = Color.DimGray,
                Location = new Point(12, 596),
                AutoSize = true
            };

            Controls.AddRange(new Control[]
            {
                lblSelect, cboPreset, lblKey, txtProfileKey, lblName, txtDisplayName, btnNewBlank,
                pnlLive, pnlAutoLearn, lblTier, numTier, lblExit, cboExitSide, chkPreferClimbDown,
                btnF5, btnF6, btnF7, btnF8, btnF9,
                lblPlatTitle, btnDelPlat, dgvPlatforms,
                lblLadTitle, btnDelLad, dgvLadders,
                lblGuide, btnSave, btnClose
            });
        }

        private void LoadProfileList()
        {
            cboPreset.Items.Clear();
            foreach (var name in MapProfileManager.ListProfileNames())
            {
                cboPreset.Items.Add(name);
            }
            if (cboPreset.Items.Contains(SelectedProfileKey))
            {
                cboPreset.SelectedItem = SelectedProfileKey;
            }
            else if (cboPreset.Items.Count > 0)
            {
                cboPreset.SelectedIndex = 0;
            }
        }

        private void SetupHotkeys()
        {
            try
            {
                globalHook = Hook.GlobalEvents();
                globalHook.KeyDown += GlobalHook_KeyDown;
                globalHook.KeyUp += GlobalHook_KeyUp;
            }
            catch { }
        }

        private void GlobalHook_KeyDown(object? sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Up) keyUpHeld = true;
            else if (e.KeyCode == Keys.Down) keyDownHeld = true;
            else if (e.KeyCode == Keys.Left) keyLeftHeld = true;
            else if (e.KeyCode == Keys.Right) keyRightHeld = true;

            if (e.KeyCode == Keys.F10) { this.BeginInvoke(ToggleAutoLearn); e.Handled = true; }
            else if (e.KeyCode == Keys.F5) { this.BeginInvoke(MarkPlatformLeft); e.Handled = true; }
            else if (e.KeyCode == Keys.F6) { this.BeginInvoke(MarkPlatformRight); e.Handled = true; }
            else if (e.KeyCode == Keys.F7) { this.BeginInvoke(MarkLadderBottom); e.Handled = true; }
            else if (e.KeyCode == Keys.F8) { this.BeginInvoke(MarkLadderTop); e.Handled = true; }
            else if (e.KeyCode == Keys.F9) { this.BeginInvoke(MarkDropPoint); e.Handled = true; }
        }

        private void GlobalHook_KeyUp(object? sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Up) keyUpHeld = false;
            else if (e.KeyCode == Keys.Down) keyDownHeld = false;
            else if (e.KeyCode == Keys.Left) keyLeftHeld = false;
            else if (e.KeyCode == Keys.Right) keyRightHeld = false;
        }

        private void ToggleAutoLearn()
        {
            if (!isAutoLearning)
            {
                autoLearner.Reset();
                isAutoLearning = true;
                lastLivePreviewRebuild = DateTime.Now;
                btnAutoLearn.Text = "⏹ DỪNG & TỔNG HỢP MAP (F10)";
                btnAutoLearn.BackColor = Color.Crimson;
                lblAutoLearnInfo.Text = "🔴 ĐANG TỰ HỌC... Hãy chạy qua lại hết các tầng + leo dây lên/xuống trong game, xong bấm F10!";
                lblAutoLearnInfo.ForeColor = Color.Crimson;
                BeepConfirm(1350);
            }
            else
            {
                isAutoLearning = false;
                btnAutoLearn.Text = "🤖 BẮT ĐẦU TỰ HỌC MAP (F10)";
                btnAutoLearn.BackColor = Color.SeaGreen;

                string name = string.IsNullOrWhiteSpace(txtDisplayName.Text) ? txtProfileKey.Text : txtDisplayName.Text;
                workingProfile = autoLearner.BuildProfile(name, chkPreferClimbDown.Checked);
                RefreshGrids();

                BeepConfirm(1700);
                lblAutoLearnInfo.Text = $"✅ Đã học xong từ {autoLearner.SampleCount} mẫu -> Tìm thấy {workingProfile.Platforms.Count} bục đứng & {workingProfile.LaddersAndRopes.Count} dây leo! Hãy bấm Lưu.";
                lblAutoLearnInfo.ForeColor = Color.DarkGreen;
                lblPendingHint.Text = "🎉 Bản đồ đã được tự động tổng hợp bên dưới! Kiểm tra lại rồi bấm '💾 LƯU MAP PROFILE & ÁP DỤNG NGAY'.";
            }
        }

        private void PollTimer_Tick(object? sender, EventArgs e)
        {
            if (detector.GetPlayerMinimapPercentage(out float xPct, out float yPct, out OpenCvSharp.Point? rawPt))
            {
                liveX = xPct;
                liveY = yPct;
                liveDetected = true;
                string rawStr = rawPt.HasValue ? $"Pixel({rawPt.Value.X}, {rawPt.Value.Y})" : "";
                lblLiveCoord.Text = $"📍 Minimap LIVE:  X = {xPct:F1}%  |  Y = {yPct:F1}%   ({rawStr})  ✅ Đã bắt chấm vàng";
                lblLiveCoord.ForeColor = Color.FromArgb(110, 231, 183);

                if (isAutoLearning)
                {
                    autoLearner.AddSample(xPct, yPct, keyUpHeld, keyDownHeld, keyLeftHeld, keyRightHeld);

                    // Cập nhật bảng xem trước trực tiếp mỗi 1.2 giây để thấy tầng & dây đang hiện ra
                    if ((DateTime.Now - lastLivePreviewRebuild).TotalMilliseconds >= 1200 && autoLearner.SampleCount >= 8)
                    {
                        lastLivePreviewRebuild = DateTime.Now;
                        string name = string.IsNullOrWhiteSpace(txtDisplayName.Text) ? txtProfileKey.Text : txtDisplayName.Text;
                        workingProfile = autoLearner.BuildProfile(name, chkPreferClimbDown.Checked);
                        RefreshGrids();
                        lblAutoLearnInfo.Text = $"🔴 ĐANG TỰ HỌC: {autoLearner.SampleCount} mẫu | Đã nhận {workingProfile.Platforms.Count} bục, {workingProfile.LaddersAndRopes.Count} dây leo... (Bấm F10 để dừng)";
                    }
                }
            }
            else
            {
                liveDetected = false;
                lblLiveCoord.Text = "⚠️ Chưa thấy chấm vàng Minimap (hãy mở cửa sổ game ở góc trên-trái màn hình)";
                lblLiveCoord.ForeColor = Color.FromArgb(252, 165, 165);
            }
        }

        private static void BeepConfirm(int freq = 1200)
        {
            Task.Run(() => { try { Console.Beep(freq, 110); } catch { } });
        }

        private void MarkPlatformLeft()
        {
            if (!liveDetected) { lblPendingHint.Text = "⚠️ Chưa thấy chấm vàng Minimap để ghi!"; return; }
            pendingPlatLeft = (liveX, liveY);
            BeepConfirm(1100);
            lblPendingHint.Text = $"✅ [F5] Đã ghi Mép TRÁI Tầng {(int)numTier.Value}: (X={liveX:F1}%, Y={liveY:F1}%) -> Hãy chạy sang mép PHẢI rồi bấm F6!";
        }

        private void MarkPlatformRight()
        {
            if (!liveDetected) { lblPendingHint.Text = "⚠️ Chưa thấy chấm vàng Minimap để ghi!"; return; }
            if (!pendingPlatLeft.HasValue)
            {
                lblPendingHint.Text = "⚠️ Hãy đứng ở mép TRÁI và bấm F5 trước khi bấm F6!";
                return;
            }

            int tier = (int)numTier.Value;
            float x1 = Math.Min(pendingPlatLeft.Value.X, liveX);
            float x2 = Math.Max(pendingPlatLeft.Value.X, liveX);
            float avgY = (pendingPlatLeft.Value.Y + liveY) / 2f;

            var plat = new PlatformInfo
            {
                Id = $"T{tier}_{workingProfile.Platforms.Count(p => p.Tier == tier) + 1}",
                Name = $"Tầng {tier} (Tự ghi)",
                X1 = (float)Math.Round(x1, 1),
                X2 = (float)Math.Round(x2, 1),
                Y = (float)Math.Round(avgY, 1),
                YLeft = Math.Abs(pendingPlatLeft.Value.Y - liveY) >= 4f ? (float)Math.Round(pendingPlatLeft.Value.Y, 1) : null,
                YRight = Math.Abs(pendingPlatLeft.Value.Y - liveY) >= 4f ? (float)Math.Round(liveY, 1) : null,
                Tier = tier,
                DropDir = chkPreferClimbDown.Checked ? "CLIMB_DOWN" : "DOWN"
            };

            workingProfile.Platforms.Add(plat);
            pendingPlatLeft = null;
            BeepConfirm(1500);
            lblPendingHint.Text = $"🎉 [F6] Đã thêm BỤC Tầng {tier}: X=[{plat.X1}% .. {plat.X2}%], Y={plat.Y}%!";
            RefreshGrids();
        }

        private void MarkLadderBottom()
        {
            if (!liveDetected) { lblPendingHint.Text = "⚠️ Chưa thấy chấm vàng Minimap để ghi!"; return; }
            int fromTier = (int)numTier.Value;
            pendingLadderBottom = (liveX, liveY, fromTier);
            BeepConfirm(1100);
            lblPendingHint.Text = $"✅ [F7] Đã ghi CHÂN DÂY từ Tầng {fromTier} (X={liveX:F1}%, YBot={liveY:F1}%) -> Hãy leo lên ĐỈNH dây rồi bấm F8!";
        }

        private void MarkLadderTop()
        {
            if (!liveDetected) { lblPendingHint.Text = "⚠️ Chưa thấy chấm vàng Minimap để ghi!"; return; }
            if (!pendingLadderBottom.HasValue)
            {
                lblPendingHint.Text = "⚠️ Hãy đứng ở CHÂN dây bấm F7 trước, rồi leo lên đỉnh bấm F8!";
                return;
            }

            var bot = pendingLadderBottom.Value;
            int toTier = Math.Max(bot.FromTier + 1, (int)numTier.Value);
            float avgX = (bot.X + liveX) / 2f;
            float yTop = Math.Min(bot.Y, liveY);
            float yBot = Math.Max(bot.Y, liveY);
            float estSec = Math.Clamp((yBot - yTop) / 11.5f, 1.4f, 5.5f);

            var ladder = new LadderOrRopeInfo
            {
                Name = $"Dây T{bot.FromTier} <-> T{toTier} (X={avgX:F1}%)",
                X = (float)Math.Round(avgX, 1),
                YTop = (float)Math.Round(yTop, 1),
                YBot = (float)Math.Round(yBot, 1),
                FromTier = bot.FromTier,
                ToTier = toTier,
                ExitSide = cboExitSide.SelectedItem?.ToString() ?? "NONE",
                UpSeconds = (float)Math.Round(estSec, 1),
                CanClimbDown = true,
                PreferClimbDown = chkPreferClimbDown.Checked
            };

            workingProfile.LaddersAndRopes.Add(ladder);
            pendingLadderBottom = null;
            BeepConfirm(1650);
            lblPendingHint.Text = $"🎉 [F8] Đã thêm DÂY LEO '{ladder.Name}' (YTop={ladder.YTop}% .. YBot={ladder.YBot}%)!";
            RefreshGrids();
        }

        private void MarkDropPoint()
        {
            if (!liveDetected) { lblPendingHint.Text = "⚠️ Chưa thấy chấm vàng Minimap để ghi!"; return; }
            int tier = (int)numTier.Value;
            var plat = workingProfile.Platforms.LastOrDefault(p => p.Tier == tier);
            if (plat != null)
            {
                plat.DropX = (float)Math.Round(liveX, 1);
                plat.DropDir = chkPreferClimbDown.Checked ? "CLIMB_DOWN" : "DOWN";
                BeepConfirm(1350);
                lblPendingHint.Text = $"🪂 [F9] Đã đặt điểm Nhảy Rơi cho {plat.Name} tại X={plat.DropX}% ({plat.DropDir})!";
                RefreshGrids();
            }
            else
            {
                lblPendingHint.Text = $"⚠️ Chưa có bục nào thuộc Tầng {tier} để gán điểm nhảy rơi (hãy ghi F5+F6 trước)!";
            }
        }

        private void RefreshGrids()
        {
            dgvPlatforms.DataSource = null;
            dgvPlatforms.DataSource = workingProfile.Platforms.Select(p => new
            {
                Tang = p.Tier,
                TenBuc = p.Name,
                Trai_X1 = $"{p.X1:F1}%",
                Phai_X2 = $"{p.X2:F1}%",
                CaoDo_Y = $"{p.Y:F1}%",
                DiemRoi_DropX = p.DropX.HasValue ? $"{p.DropX.Value:F1}%" : "---",
                CachXuong = p.DropDir
            }).ToList();

            dgvLadders.DataSource = null;
            dgvLadders.DataSource = workingProfile.LaddersAndRopes.Select(r => new
            {
                TenDay = r.Name,
                ViTri_X = $"{r.X:F1}%",
                Dinh_YTop = $"{r.YTop:F1}%",
                Chan_YBot = $"{r.YBot:F1}%",
                NoiTang = $"T{r.FromTier} -> T{r.ToTier}",
                ThoatDay = r.ExitSide,
                TreoXuong = r.PreferClimbDown ? "Trèo dây" : "Nhảy/Trèo"
            }).ToList();
        }

        private void BtnSave_Click(object? sender, EventArgs e)
        {
            string key = txtProfileKey.Text.Trim();
            if (string.IsNullOrEmpty(key))
            {
                MessageBox.Show("Vui lòng nhập tên file lưu cho Map Profile!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            workingProfile.Name = string.IsNullOrWhiteSpace(txtDisplayName.Text) ? key : txtDisplayName.Text.Trim();
            MapProfileManager.SaveProfile(key, workingProfile);
            SelectedProfileKey = key;

            MessageBox.Show(
                $"Đã lưu thành công Map Profile '{key}'!\n" +
                $"• Số bục đứng: {workingProfile.Platforms.Count}\n" +
                $"• Số dây/thang leo: {workingProfile.LaddersAndRopes.Count}\n\n" +
                $"Profile này đã được chọn làm bản đồ chạy AI mặc định.",
                "Lưu thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);

            this.DialogResult = DialogResult.OK;
            this.Close();
        }

        private void MapCalibrationForm_FormClosing(object? sender, FormClosingEventArgs e)
        {
            pollTimer.Stop();
            pollTimer.Dispose();
            if (globalHook != null)
            {
                globalHook.KeyDown -= GlobalHook_KeyDown;
                globalHook.KeyUp -= GlobalHook_KeyUp;
                globalHook.Dispose();
                globalHook = null;
            }
        }
    }
}
