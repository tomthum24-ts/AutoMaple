using Gma.System.MouseKeyHook;

namespace AutoGame
{
    public class PlaystyleTrainerForm : Form
    {
        private readonly MonsterDetector detector;
        private readonly System.Windows.Forms.Timer sampleTimer;
        private IKeyboardMouseEvents? globalHook;

        private PlaystyleModel workingModel;
        public string SelectedPlaystyleName { get; private set; }

        private bool isLearning = false;
        private int samplingBusy = 0;

        // Trạng thái phím giữ & chốt nhịp bấm nhanh (latch) để không bao giờ bỏ sót cú bấm W / E / Alt
        private volatile bool leftHeld = false;
        private volatile bool rightHeld = false;
        private volatile bool upHeld = false;
        private volatile bool downHeld = false;
        private volatile bool attackLatched = false;
        private volatile bool jumpLatched = false;
        private volatile string? buffLatched = null;
        private volatile int lastFacing = 1;
        private string lastRecordedAction = "";

        private Keys configuredAttackKey = Keys.W;
        private HashSet<Keys> configuredBuffKeys = new() { Keys.S, Keys.D, Keys.A, Keys.Q };

        // UI Controls
        private ComboBox cboSaved = null!;
        private TextBox txtName = null!;
        private TextBox txtAtkKey = null!;
        private TextBox txtJumpKey = null!;
        private CheckBox chkAppendMode = null!;
        private Button btnToggleLearn = null!;
        private Label lblLiveState = null!;
        private Label lblLastAction = null!;
        private Label lblStats = null!;
        private DataGridView dgvRecent = null!;

        public PlaystyleTrainerForm(MonsterDetector detector, string initialName, string attackKey = "w")
        {
            this.detector = detector;
            this.SelectedPlaystyleName = string.IsNullOrWhiteSpace(initialName) ? "HaiTac_LoiChoi" : initialName;
            this.workingModel = PlaystyleManager.Load(this.SelectedPlaystyleName) ?? new PlaystyleModel
            {
                Name = this.SelectedPlaystyleName,
                AttackKey = string.IsNullOrWhiteSpace(attackKey) ? "w" : attackKey.Trim().ToLower()
            };

            ParseAttackKey(this.workingModel.AttackKey);
            InitializeUI();
            LoadSavedList();
            UpdateStatsUI();

            sampleTimer = new System.Windows.Forms.Timer { Interval = 160 };
            sampleTimer.Tick += SampleTimer_Tick;
            sampleTimer.Start();

            SetupHook();
            this.FormClosing += PlaystyleTrainerForm_FormClosing;
        }

        private void ParseAttackKey(string keyStr)
        {
            if (string.IsNullOrWhiteSpace(keyStr))
            {
                configuredAttackKey = Keys.W;
                return;
            }
            if (Enum.TryParse<Keys>(keyStr.Trim(), true, out var parsed))
            {
                configuredAttackKey = parsed;
            }
            else
            {
                configuredAttackKey = Keys.W;
            }
        }

        private void InitializeUI()
        {
            this.Text = "🧠 AI Học Lối Chơi (Bạn chơi tay 2-3 phút -> AI tự bắt chước 100%)";
            this.Size = new Size(800, 560);
            this.StartPosition = FormStartPosition.CenterParent;
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.TopMost = true;

            // Hàng 1: Chọn & đặt tên bộ lối chơi
            var lblSaved = new Label { Text = "Lối chơi đã lưu:", Location = new Point(12, 16), AutoSize = true, Font = new Font("Segoe UI", 9F, FontStyle.Bold) };
            cboSaved = new ComboBox { Location = new Point(116, 12), Size = new Size(165, 24), DropDownStyle = ComboBoxStyle.DropDownList };
            cboSaved.SelectedIndexChanged += (s, e) =>
            {
                string? name = cboSaved.SelectedItem?.ToString();
                if (!string.IsNullOrEmpty(name))
                {
                    var loaded = PlaystyleManager.Load(name);
                    if (loaded != null)
                    {
                        workingModel = loaded;
                        SelectedPlaystyleName = name;
                        txtName.Text = name;
                        txtAtkKey.Text = workingModel.AttackKey;
                        ParseAttackKey(workingModel.AttackKey);
                        UpdateStatsUI();
                    }
                }
            };

            var lblName = new Label { Text = "Tên lưu:", Location = new Point(292, 16), AutoSize = true };
            txtName = new TextBox { Location = new Point(348, 12), Size = new Size(155, 24), Text = SelectedPlaystyleName };

            var lblAtk = new Label { Text = "Phím đánh:", Location = new Point(512, 16), AutoSize = true };
            txtAtkKey = new TextBox { Location = new Point(582, 12), Size = new Size(34, 24), Text = workingModel.AttackKey, TextAlign = HorizontalAlignment.Center };
            txtAtkKey.TextChanged += (s, e) => ParseAttackKey(txtAtkKey.Text);

            var lblJump = new Label { Text = "Nhảy:", Location = new Point(624, 16), AutoSize = true };
            txtJumpKey = new TextBox { Location = new Point(664, 12), Size = new Size(38, 24), Text = "e", TextAlign = HorizontalAlignment.Center };

            var btnDel = new Button { Text = "🗑 Xóa", Location = new Point(708, 11), Size = new Size(64, 26) };
            btnDel.Click += (s, e) =>
            {
                string? name = cboSaved.SelectedItem?.ToString();
                if (string.IsNullOrEmpty(name)) return;
                if (MessageBox.Show($"Xóa bộ lối chơi '{name}'?", "Xác nhận", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                {
                    PlaystyleManager.Delete(name);
                    workingModel = new PlaystyleModel { Name = "HaiTac_LoiChoi", AttackKey = txtAtkKey.Text.Trim() };
                    LoadSavedList();
                    UpdateStatsUI();
                }
            };

            // Hàng 2: Live Banner
            var pnlLive = new Panel
            {
                Location = new Point(12, 46),
                Size = new Size(760, 62),
                BackColor = Color.FromArgb(20, 28, 46),
                BorderStyle = BorderStyle.FixedSingle
            };
            lblLiveState = new Label
            {
                Text = "🧠 Đang chờ bạn bấm [F9] để bắt đầu học lối chơi...",
                ForeColor = Color.FromArgb(110, 231, 183),
                Font = new Font("Segoe UI", 10.5F, FontStyle.Bold),
                Location = new Point(12, 8),
                AutoSize = true
            };
            lblLastAction = new Label
            {
                Text = "💡 Hướng dẫn: Bấm F9 -> Vào game chơi bình thường 2-3 phút (đánh quái, nhảy, leo dây lên/xuống) -> Bấm F9 dừng -> Lưu!",
                ForeColor = Color.FromArgb(253, 224, 71),
                Font = new Font("Segoe UI", 8.5F, FontStyle.Regular),
                Location = new Point(12, 35),
                AutoSize = true
            };
            pnlLive.Controls.Add(lblLiveState);
            pnlLive.Controls.Add(lblLastAction);

            // Hàng 3: Nút Bắt đầu Học (F9) + Tùy chọn nối thêm
            btnToggleLearn = new Button
            {
                Text = "🔴 BẮT ĐẦU HỌC LỐI CHƠI (F9)",
                Location = new Point(12, 118),
                Size = new Size(255, 36),
                BackColor = Color.SeaGreen,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9.5F, FontStyle.Bold),
                FlatStyle = FlatStyle.Flat
            };
            btnToggleLearn.Click += (s, e) => ToggleLearning();

            chkAppendMode = new CheckBox
            {
                Text = "Ghi nối thêm vào dữ liệu cũ (dạy thêm để AI càng khôn hơn)",
                Location = new Point(280, 127),
                AutoSize = true,
                Checked = true
            };

            var btnClear = new Button
            {
                Text = "🧹 Xóa sạch mẫu",
                Location = new Point(652, 121),
                Size = new Size(120, 30)
            };
            btnClear.Click += (s, e) =>
            {
                workingModel.Samples.Clear();
                UpdateStatsUI();
            };

            // Hàng 4: Thống kê mẫu đã học
            lblStats = new Label
            {
                Text = "📊 Đã học: 0 tình huống",
                Location = new Point(12, 164),
                AutoSize = true,
                Font = new Font("Segoe UI", 9F, FontStyle.Bold),
                ForeColor = Color.DarkSlateBlue
            };

            // Hàng 5: Bảng 30 tình huống mới học gần nhất
            dgvRecent = new DataGridView
            {
                Location = new Point(12, 188),
                Size = new Size(760, 272),
                ReadOnly = true,
                AllowUserToAddRows = false,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill
            };

            // Hàng 6: Nút Lưu & Áp Dụng
            var btnSave = new Button
            {
                Text = "💾 LƯU LỐI CHƠI & CHỌN CHẠY NGAY",
                Location = new Point(450, 472),
                Size = new Size(230, 36),
                BackColor = Color.RoyalBlue,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9F, FontStyle.Bold)
            };
            btnSave.Click += BtnSave_Click;

            var btnClose = new Button
            {
                Text = "Đóng",
                Location = new Point(688, 472),
                Size = new Size(84, 36)
            };
            btnClose.Click += (s, e) => { this.DialogResult = DialogResult.Cancel; this.Close(); };

            var lblTip = new Label
            {
                Text = "Khuyên dùng: Chơi mẫu khoảng 200 - 600 tình huống (1.5 - 3 phút) để AI học đủ mọi góc map!",
                ForeColor = Color.DimGray,
                Location = new Point(12, 482),
                AutoSize = true
            };

            Controls.AddRange(new Control[]
            {
                lblSaved, cboSaved, lblName, txtName, lblAtk, txtAtkKey, lblJump, txtJumpKey, btnDel,
                pnlLive, btnToggleLearn, chkAppendMode, btnClear,
                lblStats, dgvRecent, lblTip, btnSave, btnClose
            });
        }

        private void LoadSavedList()
        {
            cboSaved.Items.Clear();
            foreach (var n in PlaystyleManager.ListPlaystyleNames())
            {
                cboSaved.Items.Add(n);
            }
            if (cboSaved.Items.Contains(SelectedPlaystyleName))
            {
                cboSaved.SelectedItem = SelectedPlaystyleName;
            }
            else if (cboSaved.Items.Count > 0)
            {
                cboSaved.SelectedIndex = 0;
            }
        }

        private void SetupHook()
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
            if (e.KeyCode == Keys.F9)
            {
                this.BeginInvoke(ToggleLearning);
                e.Handled = true;
                return;
            }

            if (e.KeyCode == Keys.Left) { leftHeld = true; lastFacing = -1; }
            else if (e.KeyCode == Keys.Right) { rightHeld = true; lastFacing = 1; }
            else if (e.KeyCode == Keys.Up) upHeld = true;
            else if (e.KeyCode == Keys.Down) downHeld = true;

            if (!isLearning) return;

            // Bắt phím Nhảy (E, Alt, Space hoặc phím nhảy người dùng nhập)
            Keys customJump = Keys.E;
            Enum.TryParse<Keys>(txtJumpKey.Text.Trim(), true, out customJump);
            if (e.KeyCode == customJump || e.KeyCode == Keys.LMenu || e.KeyCode == Keys.RMenu || e.KeyCode == Keys.Menu || e.KeyCode == Keys.Space)
            {
                jumpLatched = true;
            }
            else if (e.KeyCode == configuredAttackKey)
            {
                attackLatched = true;
            }
            else if (configuredBuffKeys.Contains(e.KeyCode))
            {
                buffLatched = e.KeyCode.ToString().ToLower();
            }
        }

        private void GlobalHook_KeyUp(object? sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Left) leftHeld = false;
            else if (e.KeyCode == Keys.Right) rightHeld = false;
            else if (e.KeyCode == Keys.Up) upHeld = false;
            else if (e.KeyCode == Keys.Down) downHeld = false;
        }

        private void ToggleLearning()
        {
            if (!isLearning)
            {
                if (!chkAppendMode.Checked)
                {
                    workingModel.Samples.Clear();
                }
                attackLatched = false;
                jumpLatched = false;
                buffLatched = null;
                isLearning = true;

                btnToggleLearn.Text = "⏹ DỪNG HỌC LỐI CHƠI (F9)";
                btnToggleLearn.BackColor = Color.Crimson;
                lblLiveState.Text = "🔴 ĐANG GHI NHẬN LỐI CHƠI... Hãy vào game chơi bình thường!";
                lblLiveState.ForeColor = Color.FromArgb(252, 165, 165);
                Beep(1350);
            }
            else
            {
                isLearning = false;
                btnToggleLearn.Text = "🔴 BẮT ĐẦU HỌC LỐI CHƠI (F9)";
                btnToggleLearn.BackColor = Color.SeaGreen;
                lblLiveState.Text = $"✅ Đã dừng học! Tổng cộng: {workingModel.Samples.Count} tình huống. Hãy bấm Lưu để áp dụng.";
                lblLiveState.ForeColor = Color.FromArgb(110, 231, 183);
                Beep(1700);
                UpdateStatsUI();
            }
        }

        private static void Beep(int freq)
        {
            Task.Run(() => { try { Console.Beep(freq, 110); } catch { } });
        }

        private void SampleTimer_Tick(object? sender, EventArgs e)
        {
            if (!isLearning) return;
            if (Interlocked.Exchange(ref samplingBusy, 1) == 1) return;

            // Tiêu thụ trạng thái phím chốt tại đúng thời điểm tick
            bool atk = attackLatched; attackLatched = false;
            bool jmp = jumpLatched; jumpLatched = false;
            string? buff = buffLatched; buffLatched = null;
            bool l = leftHeld, r = rightHeld, u = upHeld, d = downHeld;
            int facing = lastFacing;

            string? action = ClassifyAction(atk, jmp, buff, l, r, u, d, facing, lastRecordedAction);
            if (!string.IsNullOrEmpty(action)) lastRecordedAction = action;

            Task.Run(() =>
            {
                try
                {
                    bool hasMm = detector.GetPlayerMinimapPercentage(out float xPct, out float yPct, out _);
                    if (!hasMm)
                    {
                        this.BeginInvoke(() =>
                        {
                            lblLiveState.Text = "⚠️ Chưa thấy chấm vàng Minimap! Hãy để cửa sổ game hiện trên màn hình.";
                        });
                        return;
                    }

                    var mobPos = detector.FindNearestMonster(out _);
                    int playerX = Math.Max(640, detector.LastGameRect.Width) / 2;
                    int playerY = Math.Max(360, detector.LastGameRect.Height) / 2;

                    bool hasMob = mobPos.HasValue;
                    float mobDx = mobPos.HasValue ? (mobPos.Value.X - playerX) : 0f;
                    float mobDy = mobPos.HasValue ? (mobPos.Value.Y - playerY) : 0f;

                    if (!string.IsNullOrEmpty(action))
                    {
                        var sample = new BehaviorSample
                        {
                            X = (float)Math.Round(xPct, 1),
                            Y = (float)Math.Round(yPct, 1),
                            HasMob = hasMob,
                            MobDx = (float)Math.Round(mobDx, 0),
                            MobDy = (float)Math.Round(mobDy, 0),
                            Facing = facing,
                            Action = action,
                            HoldMs = action.StartsWith("WALK") ? 220 : action.StartsWith("CLIMB") ? 260 : 180
                        };

                        lock (workingModel.Samples)
                        {
                            workingModel.Samples.Add(sample);
                        }

                        this.BeginInvoke(() =>
                        {
                            string mobStr = hasMob ? $"Quái({mobDx:+0;-0}, {mobDy:+0;-0})" : "Không quái";
                            lblLiveState.Text = $"🔴 ĐANG HỌC: ({xPct:F1}%, {yPct:F1}%) | {mobStr} | Tổng: {workingModel.Samples.Count} mẫu";
                            lblLastAction.Text = $"⚡ Vừa ghi nhận: [{action}] tại ({sample.X}%, {sample.Y}%) — {mobStr}";

                            if (workingModel.Samples.Count % 5 == 0 || workingModel.Samples.Count <= 10)
                            {
                                UpdateStatsUI();
                            }
                        });
                    }
                    else
                    {
                        this.BeginInvoke(() =>
                        {
                            lblLiveState.Text = $"🔴 ĐANG HỌC (Chờ thao tác): Minimap ({xPct:F1}%, {yPct:F1}%) | Tổng: {workingModel.Samples.Count} mẫu";
                        });
                    }
                }
                catch { }
                finally
                {
                    Interlocked.Exchange(ref samplingBusy, 0);
                }
            });
        }

        private static string? ClassifyAction(bool atk, bool jmp, string? buff, bool left, bool right, bool up, bool down, int facing, string prevAction)
        {
            if (jmp && down) return "JUMP_DOWN";
            if (jmp && up) return "JUMP_UP";
            if (jmp && left) return "JUMP_LEFT";
            if (jmp && right) return "JUMP_RIGHT";
            if (up) return "CLIMB_UP";
            if (down) return "CLIMB_DOWN";

            // Nếu vừa đi ngang vừa bấm đánh W: xen kẽ WALK và ATTACK để AI học được cả di chuyển lẫn đánh!
            if (atk && (left || right))
            {
                if (prevAction.StartsWith("ATTACK"))
                {
                    return left ? "WALK_LEFT" : "WALK_RIGHT";
                }
                return left ? "ATTACK_LEFT" : "ATTACK_RIGHT";
            }

            if (atk) return (left || (!right && facing < 0)) ? "ATTACK_LEFT" : "ATTACK_RIGHT";
            if (left) return "WALK_LEFT";
            if (right) return "WALK_RIGHT";
            if (!string.IsNullOrEmpty(buff)) return $"BUFF:{buff}";
            return null;
        }

        private void UpdateStatsUI()
        {
            List<BehaviorSample> snapshot;
            lock (workingModel.Samples)
            {
                snapshot = workingModel.Samples.ToList();
            }

            int walkCnt = snapshot.Count(s => s.Action.StartsWith("WALK"));
            int jumpCnt = snapshot.Count(s => s.Action.StartsWith("JUMP"));
            int climbCnt = snapshot.Count(s => s.Action.StartsWith("CLIMB"));
            int atkCnt = snapshot.Count(s => s.Action.StartsWith("ATTACK"));
            int buffCnt = snapshot.Count(s => s.Action.StartsWith("BUFF"));

            lblStats.Text = $"📊 Tổng đã học: {snapshot.Count} tình huống   |   Đi bộ: {walkCnt}   |   Nhảy: {jumpCnt}   |   Leo dây: {climbCnt}   |   Đánh: {atkCnt}   |   Buff: {buffCnt}";

            dgvRecent.DataSource = null;
            dgvRecent.DataSource = snapshot
                .AsEnumerable()
                .Reverse()
                .Take(35)
                .Select((s, idx) => new
                {
                    STT = snapshot.Count - idx,
                    Minimap = $"({s.X:F1}%, {s.Y:F1}%)",
                    Quai = s.HasMob ? $"dx={s.MobDx:+0;-0}, dy={s.MobDy:+0;-0}" : "Trống",
                    Huong = s.Facing > 0 ? "Phải" : "Trái",
                    HanhDong = s.Action
                })
                .ToList();
        }

        private void BtnSave_Click(object? sender, EventArgs e)
        {
            if (isLearning) ToggleLearning();

            string name = txtName.Text.Trim();
            if (string.IsNullOrEmpty(name))
            {
                MessageBox.Show("Vui lòng nhập tên bộ lối chơi!", "Thông báo", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (workingModel.Samples.Count < 10)
            {
                MessageBox.Show("Chưa đủ mẫu học (cần ít nhất 10 tình huống).\nHãy bấm [F9] rồi vào game chơi thử 1-2 phút trước khi lưu nhé!", "Chưa đủ dữ liệu", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            workingModel.AttackKey = string.IsNullOrWhiteSpace(txtAtkKey.Text) ? "w" : txtAtkKey.Text.Trim().ToLower();
            PlaystyleManager.Save(name, workingModel);
            SelectedPlaystyleName = workingModel.Name;

            MessageBox.Show(
                $"Đã lưu bộ lối chơi '{SelectedPlaystyleName}' ({workingModel.Samples.Count} tình huống)!\n\n" +
                $"Chế độ 'AI_HocLoiChoi' đã được chọn sẵn — bạn chỉ cần bấm Start (F12) để AI tự mô phỏng lại đúng lối chơi của bạn!",
                "Lưu thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);

            this.DialogResult = DialogResult.OK;
            this.Close();
        }

        private void PlaystyleTrainerForm_FormClosing(object? sender, FormClosingEventArgs e)
        {
            isLearning = false;
            sampleTimer.Stop();
            sampleTimer.Dispose();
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
