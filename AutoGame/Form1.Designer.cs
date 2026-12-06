namespace AutoGame
{
    partial class Form1
    {
        /// <summary>
        ///  Required designer variable.
        /// </summary>
        private System.ComponentModel.IContainer components = null;

        /// <summary>
        ///  Clean up any resources being used.
        /// </summary>
        /// <param name="disposing">true if managed resources should be disposed; otherwise, false.</param>
        protected override void Dispose(bool disposing)
        {
            if (disposing && (components != null))
            {
                components.Dispose();
            }
            base.Dispose(disposing);
        }

        #region Windows Form Designer generated code

        /// <summary>
        ///  Required method for Designer support - do not modify
        ///  the contents of this method with the code editor.
        /// </summary>
        private void InitializeComponent()
        {
            button1 = new Button();
            button2 = new Button();
            button3 = new Button();
            dataGridView1 = new DataGridView();
            button4 = new Button();
            domainUpDown1 = new DomainUpDown();
            label1 = new Label();
            textBox1 = new TextBox();
            comboBox1 = new ComboBox();
            Jump = new DomainUpDown();
            label2 = new Label();
            labelMap = new Label();
            cboMap = new ComboBox();
            labelNewMap = new Label();
            txtMapName = new TextBox();
            btnSaveMap = new Button();
            btnDeleteMap = new Button();
            btnOpenTemplates = new Button();
            btnTestArduino = new Button();
            lblStatus = new Label();
            labelAttackKey = new Label();
            txtAttackKey = new TextBox();
            chkKiting = new CheckBox();
            chkAutoBuff = new CheckBox();
            txtBuffKey = new TextBox();
            txtBuffInterval = new TextBox();
            labelBuffSec = new Label();
            chkCaptchaAlarm = new CheckBox();
            lblRadarHUD = new Label();
            labelAiMap = new Label();
            cboAiMap = new ComboBox();
            btnCalibrateMap = new Button();
            btnTrainPlaystyle = new Button();
            btnMarkUp = new Button();
            btnMarkDown = new Button();
            lblT2Rounds = new Label();
            numT2Rounds = new NumericUpDown();
            lblTwoPointInfo = new Label();
            labelAtkCount = new Label();
            numAtkMin = new NumericUpDown();
            labelAtkDash = new Label();
            numAtkMax = new NumericUpDown();
            btnTestAlarm = new Button();
            ((System.ComponentModel.ISupportInitialize)dataGridView1).BeginInit();
            ((System.ComponentModel.ISupportInitialize)numT2Rounds).BeginInit();
            ((System.ComponentModel.ISupportInitialize)numAtkMin).BeginInit();
            ((System.ComponentModel.ISupportInitialize)numAtkMax).BeginInit();
            SuspendLayout();
            // 
            // labelMap
            // 
            labelMap.AutoSize = true;
            labelMap.Font = new Font("Segoe UI", 9F, FontStyle.Bold);
            labelMap.Location = new Point(10, 16);
            labelMap.Name = "labelMap";
            labelMap.Size = new Size(65, 15);
            labelMap.TabIndex = 11;
            labelMap.Text = "Chọn Map:";
            // 
            // cboMap
            // 
            cboMap.DropDownStyle = ComboBoxStyle.DropDownList;
            cboMap.FormattingEnabled = true;
            cboMap.Location = new Point(80, 12);
            cboMap.Name = "cboMap";
            cboMap.Size = new Size(160, 23);
            cboMap.TabIndex = 12;
            cboMap.SelectedIndexChanged += cboMap_SelectedIndexChanged;
            // 
            // labelNewMap
            // 
            labelNewMap.AutoSize = true;
            labelNewMap.Location = new Point(250, 16);
            labelNewMap.Name = "labelNewMap";
            labelNewMap.Size = new Size(55, 15);
            labelNewMap.TabIndex = 13;
            labelNewMap.Text = "Tên Map:";
            // 
            // txtMapName
            // 
            txtMapName.Location = new Point(310, 12);
            txtMapName.Name = "txtMapName";
            txtMapName.PlaceholderText = "Nhập tên map...";
            txtMapName.Size = new Size(150, 23);
            txtMapName.TabIndex = 14;
            // 
            // btnSaveMap
            // 
            btnSaveMap.Location = new Point(470, 11);
            btnSaveMap.Name = "btnSaveMap";
            btnSaveMap.Size = new Size(95, 25);
            btnSaveMap.TabIndex = 15;
            btnSaveMap.Text = "💾 Lưu Map";
            btnSaveMap.UseVisualStyleBackColor = true;
            btnSaveMap.Click += btnSaveMap_Click;
            // 
            // btnDeleteMap
            // 
            btnDeleteMap.Location = new Point(575, 11);
            btnDeleteMap.Name = "btnDeleteMap";
            btnDeleteMap.Size = new Size(90, 25);
            btnDeleteMap.TabIndex = 16;
            btnDeleteMap.Text = "🗑 Xóa Map";
            btnDeleteMap.UseVisualStyleBackColor = true;
            btnDeleteMap.Click += btnDeleteMap_Click;
            // 
            // dataGridView1
            // 
            dataGridView1.ColumnHeadersHeightSizeMode = DataGridViewColumnHeadersHeightSizeMode.AutoSize;
            dataGridView1.Location = new Point(10, 45);
            dataGridView1.Margin = new Padding(3, 2, 3, 2);
            dataGridView1.Name = "dataGridView1";
            dataGridView1.RowHeadersWidth = 51;
            dataGridView1.Size = new Size(679, 218);
            dataGridView1.TabIndex = 3;
            // 
            // btnOpenTemplates
            // 
            btnOpenTemplates.Location = new Point(289, 270);
            btnOpenTemplates.Margin = new Padding(3, 2, 3, 2);
            btnOpenTemplates.Name = "btnOpenTemplates";
            btnOpenTemplates.Size = new Size(82, 24);
            btnOpenTemplates.TabIndex = 17;
            btnOpenTemplates.Text = "📁 Mẫu quái";
            btnOpenTemplates.UseVisualStyleBackColor = true;
            btnOpenTemplates.Click += btnOpenTemplates_Click;
            // 
            // btnTestArduino
            // 
            btnTestArduino.Location = new Point(376, 270);
            btnTestArduino.Margin = new Padding(3, 2, 3, 2);
            btnTestArduino.Name = "btnTestArduino";
            btnTestArduino.Size = new Size(106, 24);
            btnTestArduino.TabIndex = 19;
            btnTestArduino.Text = "⚡ Test Arduino";
            btnTestArduino.UseVisualStyleBackColor = true;
            btnTestArduino.Click += btnTestArduino_Click;
            // 
            // button1
            // 
            button1.Location = new Point(590, 300);
            button1.Margin = new Padding(3, 2, 3, 2);
            button1.Name = "button1";
            button1.Size = new Size(100, 24);
            button1.TabIndex = 0;
            button1.Text = "Start (F12)";
            button1.UseVisualStyleBackColor = true;
            button1.Click += button1_Click;
            // 
            // button2
            // 
            button2.Location = new Point(376, 300);
            button2.Margin = new Padding(3, 2, 3, 2);
            button2.Name = "button2";
            button2.Size = new Size(106, 24);
            button2.TabIndex = 1;
            button2.Text = "Start Record";
            button2.UseVisualStyleBackColor = true;
            button2.Click += button2_Click;
            // 
            // button3
            // 
            button3.Location = new Point(487, 300);
            button3.Margin = new Padding(3, 2, 3, 2);
            button3.Name = "button3";
            button3.Size = new Size(97, 24);
            button3.TabIndex = 2;
            button3.Text = "Stop";
            button3.UseVisualStyleBackColor = true;
            button3.Click += button3_Click;
            // 
            // button4
            // 
            button4.Location = new Point(289, 300);
            button4.Margin = new Padding(3, 2, 3, 2);
            button4.Name = "button4";
            button4.Size = new Size(82, 24);
            button4.TabIndex = 4;
            button4.Text = "Export data";
            button4.UseVisualStyleBackColor = true;
            button4.Click += button4_Click;
            // 
            // domainUpDown1
            // 
            domainUpDown1.Location = new Point(163, 299);
            domainUpDown1.Name = "domainUpDown1";
            domainUpDown1.Size = new Size(120, 23);
            domainUpDown1.TabIndex = 5;
            domainUpDown1.Text = "999";
            // 
            // label1
            // 
            label1.AutoSize = true;
            label1.Location = new Point(113, 304);
            label1.Name = "label1";
            label1.Size = new Size(35, 15);
            label1.TabIndex = 6;
            label1.Text = "Relay";
            // 
            // textBox1
            // 
            textBox1.Location = new Point(7, 300);
            textBox1.Name = "textBox1";
            textBox1.Size = new Size(100, 23);
            textBox1.TabIndex = 7;
            textBox1.Text = "COM3";
            textBox1.TextChanged += textBox1_TextChanged;
            // 
            // comboBox1
            // 
            comboBox1.FormattingEnabled = true;
            comboBox1.Location = new Point(7, 271);
            comboBox1.Name = "comboBox1";
            comboBox1.Size = new Size(100, 23);
            comboBox1.TabIndex = 8;
            // 
            // Jump
            // 
            Jump.Location = new Point(163, 270);
            Jump.Name = "Jump";
            Jump.Size = new Size(120, 23);
            Jump.TabIndex = 9;
            Jump.Text = "8";
            // 
            // label2
            // 
            label2.AutoSize = true;
            label2.Location = new Point(113, 278);
            label2.Name = "label2";
            label2.Size = new Size(36, 15);
            label2.TabIndex = 10;
            label2.Text = "Jump";
            label2.Click += label2_Click;
            // 
            // chkKiting
            // 
            chkKiting.AutoSize = true;
            chkKiting.Checked = true;
            chkKiting.CheckState = CheckState.Checked;
            chkKiting.Location = new Point(10, 330);
            chkKiting.Name = "chkKiting";
            chkKiting.Size = new Size(150, 19);
            chkKiting.TabIndex = 22;
            chkKiting.Text = "Kiting né quái áp sát";
            chkKiting.UseVisualStyleBackColor = true;
            // 
            // chkAutoBuff
            // 
            chkAutoBuff.AutoSize = true;
            chkAutoBuff.Checked = true;
            chkAutoBuff.CheckState = CheckState.Checked;
            chkAutoBuff.Location = new Point(170, 330);
            chkAutoBuff.Name = "chkAutoBuff";
            chkAutoBuff.Size = new Size(79, 19);
            chkAutoBuff.TabIndex = 23;
            chkAutoBuff.Text = "Auto Buff:";
            chkAutoBuff.UseVisualStyleBackColor = true;
            // 
            // txtBuffKey
            // 
            txtBuffKey.Location = new Point(252, 328);
            txtBuffKey.Name = "txtBuffKey";
            txtBuffKey.Size = new Size(35, 23);
            txtBuffKey.TabIndex = 24;
            txtBuffKey.Text = "s";
            txtBuffKey.TextAlign = HorizontalAlignment.Center;
            // 
            // txtBuffInterval
            // 
            txtBuffInterval.Location = new Point(292, 328);
            txtBuffInterval.Name = "txtBuffInterval";
            txtBuffInterval.Size = new Size(40, 23);
            txtBuffInterval.TabIndex = 25;
            txtBuffInterval.Text = "120";
            txtBuffInterval.TextAlign = HorizontalAlignment.Center;
            // 
            // labelBuffSec
            // 
            labelBuffSec.AutoSize = true;
            labelBuffSec.Location = new Point(335, 331);
            labelBuffSec.Name = "labelBuffSec";
            labelBuffSec.Size = new Size(13, 15);
            labelBuffSec.TabIndex = 26;
            labelBuffSec.Text = "s";
            // 
            // chkCaptchaAlarm
            // 
            chkCaptchaAlarm.AutoSize = true;
            chkCaptchaAlarm.Checked = true;
            chkCaptchaAlarm.CheckState = CheckState.Checked;
            chkCaptchaAlarm.Location = new Point(365, 330);
            chkCaptchaAlarm.Name = "chkCaptchaAlarm";
            chkCaptchaAlarm.Size = new Size(182, 19);
            chkCaptchaAlarm.TabIndex = 27;
            chkCaptchaAlarm.Text = "Còi hú Captcha (Góc dưới-phải)";
            chkCaptchaAlarm.UseVisualStyleBackColor = true;
            // 
            // btnTestAlarm
            // 
            btnTestAlarm.BackColor = Color.MistyRose;
            btnTestAlarm.Location = new Point(558, 326);
            btnTestAlarm.Name = "btnTestAlarm";
            btnTestAlarm.Size = new Size(80, 24);
            btnTestAlarm.TabIndex = 42;
            btnTestAlarm.Text = "🔊 Test Còi";
            btnTestAlarm.UseVisualStyleBackColor = false;
            btnTestAlarm.Click += btnTestAlarm_Click;
            // 
            // labelAiMap
            // 
            labelAiMap.AutoSize = true;
            labelAiMap.Font = new Font("Segoe UI", 9F, FontStyle.Bold);
            labelAiMap.Location = new Point(10, 360);
            labelAiMap.Name = "labelAiMap";
            labelAiMap.Size = new Size(106, 15);
            labelAiMap.TabIndex = 29;
            labelAiMap.Text = "Map AI (Đa tầng):";
            // 
            // cboAiMap
            // 
            cboAiMap.DropDownStyle = ComboBoxStyle.DropDownList;
            cboAiMap.FormattingEnabled = true;
            cboAiMap.Location = new Point(122, 356);
            cboAiMap.Name = "cboAiMap";
            cboAiMap.Size = new Size(185, 23);
            cboAiMap.TabIndex = 30;
            cboAiMap.SelectedIndexChanged += cboAiMap_SelectedIndexChanged;
            // 
            // btnCalibrateMap
            // 
            btnCalibrateMap.BackColor = Color.LightGoldenrodYellow;
            btnCalibrateMap.Location = new Point(316, 355);
            btnCalibrateMap.Name = "btnCalibrateMap";
            btnCalibrateMap.Size = new Size(155, 25);
            btnCalibrateMap.TabIndex = 31;
            btnCalibrateMap.Text = "🤖 Tự Học / Ghi Map";
            btnCalibrateMap.UseVisualStyleBackColor = false;
            btnCalibrateMap.Click += btnCalibrateMap_Click;
            // 
            // btnTrainPlaystyle
            // 
            btnTrainPlaystyle.BackColor = Color.Lavender;
            btnTrainPlaystyle.Font = new Font("Segoe UI", 8.5F, FontStyle.Bold);
            btnTrainPlaystyle.Location = new Point(478, 355);
            btnTrainPlaystyle.Name = "btnTrainPlaystyle";
            btnTrainPlaystyle.Size = new Size(160, 25);
            btnTrainPlaystyle.TabIndex = 32;
            btnTrainPlaystyle.Text = "🧠 AI Học Lối Chơi";
            btnTrainPlaystyle.UseVisualStyleBackColor = false;
            btnTrainPlaystyle.Click += btnTrainPlaystyle_Click;
            // 
            // btnMarkUp
            // 
            btnMarkUp.BackColor = Color.FromArgb(220, 252, 231);
            btnMarkUp.Font = new Font("Segoe UI", 8.5F, FontStyle.Bold);
            btnMarkUp.Location = new Point(10, 386);
            btnMarkUp.Name = "btnMarkUp";
            btnMarkUp.Size = new Size(148, 25);
            btnMarkUp.TabIndex = 33;
            btnMarkUp.Text = "📍 F7: Điểm JUMP_UP";
            btnMarkUp.UseVisualStyleBackColor = false;
            btnMarkUp.Click += btnMarkUp_Click;
            // 
            // btnMarkDown
            // 
            btnMarkDown.BackColor = Color.FromArgb(254, 243, 199);
            btnMarkDown.Font = new Font("Segoe UI", 8.5F, FontStyle.Bold);
            btnMarkDown.Location = new Point(164, 386);
            btnMarkDown.Name = "btnMarkDown";
            btnMarkDown.Size = new Size(162, 25);
            btnMarkDown.TabIndex = 34;
            btnMarkDown.Text = "📍 F8: Điểm JUMP_DOWN";
            btnMarkDown.UseVisualStyleBackColor = false;
            btnMarkDown.Click += btnMarkDown_Click;
            // 
            // lblT2Rounds
            // 
            lblT2Rounds.AutoSize = true;
            lblT2Rounds.Location = new Point(332, 391);
            lblT2Rounds.Name = "lblT2Rounds";
            lblT2Rounds.Size = new Size(50, 15);
            lblT2Rounds.TabIndex = 35;
            lblT2Rounds.Text = "Lượt T2:";
            // 
            // numT2Rounds
            // 
            numT2Rounds.Location = new Point(384, 387);
            numT2Rounds.Maximum = new decimal(new int[] { 10, 0, 0, 0 });
            numT2Rounds.Minimum = new decimal(new int[] { 1, 0, 0, 0 });
            numT2Rounds.Name = "numT2Rounds";
            numT2Rounds.Size = new Size(44, 23);
            numT2Rounds.TabIndex = 36;
            numT2Rounds.Value = new decimal(new int[] { 1, 0, 0, 0 });
            numT2Rounds.ValueChanged += numT2Rounds_ValueChanged;
            // 
            // lblTwoPointInfo
            // 
            lblTwoPointInfo.AutoSize = true;
            lblTwoPointInfo.Font = new Font("Segoe UI", 8.5F, FontStyle.Bold);
            lblTwoPointInfo.ForeColor = Color.DarkGreen;
            lblTwoPointInfo.Location = new Point(436, 391);
            lblTwoPointInfo.Name = "lblTwoPointInfo";
            lblTwoPointInfo.Size = new Size(180, 15);
            lblTwoPointInfo.TabIndex = 37;
            lblTwoPointInfo.Text = "2 Điểm: Bấm F7 & F8 trong game";
            // 
            // lblRadarHUD
            // 
            lblRadarHUD.AutoSize = true;
            lblRadarHUD.Font = new Font("Segoe UI", 9F, FontStyle.Bold);
            lblRadarHUD.ForeColor = Color.DarkCyan;
            lblRadarHUD.Location = new Point(10, 418);
            lblRadarHUD.Name = "lblRadarHUD";
            lblRadarHUD.Size = new Size(270, 15);
            lblRadarHUD.TabIndex = 28;
            lblRadarHUD.Text = "HUD: Minimap (50.0%, 50.0%) | Bục: Sẵn sàng";
            // 
            // lblStatus
            // 
            lblStatus.AutoSize = true;
            lblStatus.Font = new Font("Segoe UI", 9F, FontStyle.Regular);
            lblStatus.ForeColor = Color.DarkSlateBlue;
            lblStatus.Location = new Point(10, 442);
            lblStatus.Name = "lblStatus";
            lblStatus.Size = new Size(120, 15);
            lblStatus.TabIndex = 18;
            lblStatus.Text = "Trạng thái: Sẵn sàng.";
            // 
            // labelAttackKey
            // 
            labelAttackKey.AutoSize = true;
            labelAttackKey.Location = new Point(486, 274);
            labelAttackKey.Name = "labelAttackKey";
            labelAttackKey.Size = new Size(38, 15);
            labelAttackKey.TabIndex = 20;
            labelAttackKey.Text = "Phím:";
            // 
            // txtAttackKey
            // 
            txtAttackKey.Location = new Point(526, 271);
            txtAttackKey.Name = "txtAttackKey";
            txtAttackKey.Size = new Size(32, 23);
            txtAttackKey.TabIndex = 21;
            txtAttackKey.Text = "w";
            txtAttackKey.TextAlign = HorizontalAlignment.Center;
            // 
            // labelAtkCount
            // 
            labelAtkCount.AutoSize = true;
            labelAtkCount.Location = new Point(563, 274);
            labelAtkCount.Name = "labelAtkCount";
            labelAtkCount.Size = new Size(42, 15);
            labelAtkCount.TabIndex = 38;
            labelAtkCount.Text = "Số lần:";
            // 
            // numAtkMin
            // 
            numAtkMin.Location = new Point(608, 271);
            numAtkMin.Maximum = new decimal(new int[] { 15, 0, 0, 0 });
            numAtkMin.Minimum = new decimal(new int[] { 1, 0, 0, 0 });
            numAtkMin.Name = "numAtkMin";
            numAtkMin.Size = new Size(36, 23);
            numAtkMin.TabIndex = 39;
            numAtkMin.Value = new decimal(new int[] { 3, 0, 0, 0 });
            numAtkMin.ValueChanged += numAtkRange_ValueChanged;
            // 
            // labelAtkDash
            // 
            labelAtkDash.AutoSize = true;
            labelAtkDash.Location = new Point(645, 274);
            labelAtkDash.Name = "labelAtkDash";
            labelAtkDash.Size = new Size(10, 15);
            labelAtkDash.TabIndex = 40;
            labelAtkDash.Text = "-";
            // 
            // numAtkMax
            // 
            numAtkMax.Location = new Point(656, 271);
            numAtkMax.Maximum = new decimal(new int[] { 15, 0, 0, 0 });
            numAtkMax.Minimum = new decimal(new int[] { 1, 0, 0, 0 });
            numAtkMax.Name = "numAtkMax";
            numAtkMax.Size = new Size(36, 23);
            numAtkMax.TabIndex = 41;
            numAtkMax.Value = new decimal(new int[] { 5, 0, 0, 0 });
            numAtkMax.ValueChanged += numAtkRange_ValueChanged;
            // 
            // Form1
            // 
            AutoScaleDimensions = new SizeF(7F, 15F);
            AutoScaleMode = AutoScaleMode.Font;
            ClientSize = new Size(700, 468);
            Controls.Add(btnTestAlarm);
            Controls.Add(numAtkMax);
            Controls.Add(labelAtkDash);
            Controls.Add(numAtkMin);
            Controls.Add(labelAtkCount);
            Controls.Add(lblTwoPointInfo);
            Controls.Add(numT2Rounds);
            Controls.Add(lblT2Rounds);
            Controls.Add(btnMarkDown);
            Controls.Add(btnMarkUp);
            Controls.Add(btnTrainPlaystyle);
            Controls.Add(btnCalibrateMap);
            Controls.Add(cboAiMap);
            Controls.Add(labelAiMap);
            Controls.Add(lblRadarHUD);
            Controls.Add(chkCaptchaAlarm);
            Controls.Add(labelBuffSec);
            Controls.Add(txtBuffInterval);
            Controls.Add(txtBuffKey);
            Controls.Add(chkAutoBuff);
            Controls.Add(chkKiting);
            Controls.Add(txtAttackKey);
            Controls.Add(labelAttackKey);
            Controls.Add(lblStatus);
            Controls.Add(btnTestArduino);
            Controls.Add(btnOpenTemplates);
            Controls.Add(btnDeleteMap);
            Controls.Add(btnSaveMap);
            Controls.Add(txtMapName);
            Controls.Add(labelNewMap);
            Controls.Add(cboMap);
            Controls.Add(labelMap);
            Controls.Add(label2);
            Controls.Add(Jump);
            Controls.Add(comboBox1);
            Controls.Add(textBox1);
            Controls.Add(label1);
            Controls.Add(domainUpDown1);
            Controls.Add(button4);
            Controls.Add(dataGridView1);
            Controls.Add(button3);
            Controls.Add(button2);
            Controls.Add(button1);
            Margin = new Padding(3, 2, 3, 2);
            Name = "Form1";
            Text = "AutoMaple - Hardware Keyboard Bot";
            ((System.ComponentModel.ISupportInitialize)dataGridView1).EndInit();
            ((System.ComponentModel.ISupportInitialize)numT2Rounds).EndInit();
            ((System.ComponentModel.ISupportInitialize)numAtkMin).EndInit();
            ((System.ComponentModel.ISupportInitialize)numAtkMax).EndInit();
            ResumeLayout(false);
            PerformLayout();
        }

        #endregion

        private Button button1;
        private Button button2;
        private Button button3;
        private DataGridView dataGridView1;
        private Button button4;
        private DomainUpDown domainUpDown1;
        private Label label1;
        private TextBox textBox1;
        private ComboBox comboBox1;
        private DomainUpDown Jump;
        private Label label2;
        private Label labelMap;
        private ComboBox cboMap;
        private Label labelNewMap;
        private TextBox txtMapName;
        private Button btnSaveMap;
        private Button btnDeleteMap;
        private Button btnOpenTemplates;
        private Button btnTestArduino;
        private Label lblStatus;
        private Label labelAttackKey;
        private TextBox txtAttackKey;
        private CheckBox chkKiting;
        private CheckBox chkAutoBuff;
        private TextBox txtBuffKey;
        private TextBox txtBuffInterval;
        private Label labelBuffSec;
        private CheckBox chkCaptchaAlarm;
        private Label lblRadarHUD;
        private Label labelAiMap;
        private ComboBox cboAiMap;
        private Button btnCalibrateMap;
        private Button btnTrainPlaystyle;
        private Button btnMarkUp;
        private Button btnMarkDown;
        private Label lblT2Rounds;
        private NumericUpDown numT2Rounds;
        private Label lblTwoPointInfo;
        private Label labelAtkCount;
        private NumericUpDown numAtkMin;
        private Label labelAtkDash;
        private NumericUpDown numAtkMax;
        private Button btnTestAlarm;
    }
}
