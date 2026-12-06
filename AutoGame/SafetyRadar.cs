using OpenCvSharp;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO.Ports;
using System.Media;

namespace AutoGame
{
    public class SafetyRadar
    {
        private readonly Random rand = new();
        private readonly List<(string Name, Mat Template)> captchaTemplates = new();

        // 1. Cấu hình Buff định kỳ
        public bool AutoBuffEnabled { get; set; } = true;
        public string BuffKeys { get; set; } = "s"; // Có thể là "s,d" hoặc "f1,f2"
        public int BuffIntervalSeconds { get; set; } = 120;
        private DateTime lastBuffTime = DateTime.MinValue;

        // 2. Cấu hình Micro-AFK mô phỏng người thật
        public bool HumanizerAfkEnabled { get; set; } = true;
        private DateTime nextAfkTime = DateTime.Now.AddMinutes(7);

        // 3. Cấu hình Captcha ("Prepare Transparent Shape Search" ở góc dưới bên phải)
        public bool CaptchaAlarmEnabled { get; set; } = true;
        public bool IsCaptchaDetected { get; private set; } = false;
        public string LastCaptchaReason { get; private set; } = string.Empty;
        private DateTime lastAlarmTime = DateTime.MinValue;

        public event Action<string>? OnLog;

        public SafetyRadar()
        {
            // Lần buff đầu tiên sau 10 giây chạy
            lastBuffTime = DateTime.Now.AddSeconds(-BuffIntervalSeconds + 10);
            ScheduleNextAfk();
            LoadCaptchaTemplates();
        }

        private void ScheduleNextAfk()
        {
            nextAfkTime = DateTime.Now.AddMinutes(rand.Next(6, 12));
        }

        public void LoadCaptchaTemplates()
        {
            foreach (var item in captchaTemplates)
            {
                item.Template.Dispose();
            }
            captchaTemplates.Clear();

            string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "CaptchaTemplates");
            if (!Directory.Exists(dir)) return;

            foreach (var ext in new[] { "*.png", "*.jpg", "*.bmp" })
            {
                foreach (var file in Directory.GetFiles(dir, ext))
                {
                    try
                    {
                        Mat mat = Cv2.ImRead(file, ImreadModes.Color);
                        if (!mat.Empty())
                        {
                            captchaTemplates.Add((Path.GetFileNameWithoutExtension(file), mat));
                        }
                    }
                    catch { }
                }
            }
        }

        /// <summary>
        /// Chụp nhanh vùng góc dưới bên phải cửa sổ game (nơi hiện bảng Prepare Transparent Shape Search)
        /// và kiểm tra Captcha cực nhanh (~5-12ms, không làm chậm bot!).
        /// </summary>
        public bool CheckCaptchaBottomRight(MonsterDetector detector, out string matchedDetail)
        {
            matchedDetail = string.Empty;
            if (!CaptchaAlarmEnabled)
            {
                IsCaptchaDetected = false;
                return false;
            }

            try
            {
                Rectangle bounds = detector.GetGameWindowBounds();
                // Quét vùng 60% bên phải × 75% phía dưới (bao trọn góc dưới-phải và cả vùng lệch vào giữa nếu đổi phân giải)
                int rx = bounds.X + (int)(bounds.Width * 0.40);
                int ry = bounds.Y + (int)(bounds.Height * 0.25);
                int rw = Math.Max(200, bounds.Width - (int)(bounds.Width * 0.40));
                int rh = Math.Max(200, bounds.Height - (int)(bounds.Height * 0.25));

                using Bitmap cropBmp = new Bitmap(rw, rh, PixelFormat.Format24bppRgb);
                using (Graphics g = Graphics.FromImage(cropBmp))
                {
                    g.CopyFromScreen(rx, ry, 0, 0, cropBmp.Size, CopyPixelOperation.SourceCopy);
                }

                using Mat cropMat = MonsterDetector.BitmapToMat(cropBmp);
                return CheckCaptcha(cropMat, out matchedDetail);
            }
            catch
            {
                return false;
            }
        }

        public bool CheckCaptcha(Mat screenMat) => CheckCaptcha(screenMat, out _);

        /// <summary>
        /// Phát hiện bảng "Prepare Transparent Shape Search" (báo trước 3 giây) với độ chính xác cực cao:
        /// 1. So khớp ảnh mẫu đa tỉ lệ (Prepare Transparent Shape Search header + 3 icon mục tiêu màu hồng).
        /// 2. Dự phòng nhận diện hình học + màu sắc: khung hộp xám đen phẳng chứa >= 2 vòng tâm ngắm màu hồng.
        /// </summary>
        public bool CheckCaptcha(Mat screenMat, out string matchedDetail)
        {
            matchedDetail = string.Empty;
            if (!CaptchaAlarmEnabled || screenMat.Empty())
            {
                IsCaptchaDetected = false;
                return false;
            }

            try
            {
                // =========================================================================
                // 1. SO KHỚP ẢNH MẪU ĐA TỈ LỆ (TEMPLATE MATCHING: 0.70x -> 1.25x)
                // =========================================================================
                if (captchaTemplates.Count > 0)
                {
                    double[] scales = { 1.0, 0.85, 1.15, 0.72, 1.28 };
                    foreach (var (name, tpl) in captchaTemplates)
                    {
                        foreach (double scale in scales)
                        {
                            int tw = (int)Math.Round(tpl.Width * scale);
                            int th = (int)Math.Round(tpl.Height * scale);
                            if (tw < 40 || th < 20 || tw >= screenMat.Width || th >= screenMat.Height) continue;

                            using Mat resized = (Math.Abs(scale - 1.0) < 0.01)
                                ? tpl.Clone()
                                : tpl.Resize(new OpenCvSharp.Size(tw, th));

                            using Mat res = new Mat();
                            Cv2.MatchTemplate(screenMat, resized, res, TemplateMatchModes.CCoeffNormed);
                            Cv2.MinMaxLoc(res, out _, out double maxVal, out _, out _);

                            if (maxVal >= 0.72)
                            {
                                matchedDetail = $"Khớp mẫu [{name}] ({(int)(maxVal * 100)}%)";
                                LastCaptchaReason = matchedDetail;
                                IsCaptchaDetected = true;
                                TriggerAlarm($"🚨 PHÁT HIỆN BẢNG CAPCHA (Transparent Shape Search) — {matchedDetail}!");
                                return true;
                            }
                        }
                    }
                }

                // =========================================================================
                // 2. DỰ PHÒNG ĐẶC TRƯNG MÀU SẮC: KHUNG XÁM ĐEN PHẲNG + >= 2 VÒNG TÂM HỒNG
                // =========================================================================
                using Mat hsv = new Mat();
                Cv2.CvtColor(screenMat, hsv, ColorConversionCodes.BGR2HSV);

                // Nền khung bảng Captcha xám đen phẳng (RGB ~ 44..54 => S <= 24, V ~ 32..68)
                using Mat darkPanelMask = new Mat();
                Cv2.InRange(hsv, new Scalar(0, 0, 32), new Scalar(180, 24, 68), darkPanelMask);

                using Mat kernel = Cv2.GetStructuringElement(MorphShapes.Rect, new OpenCvSharp.Size(9, 9));
                Cv2.MorphologyEx(darkPanelMask, darkPanelMask, MorphTypes.Close, kernel);

                Cv2.FindContours(darkPanelMask, out OpenCvSharp.Point[][] darkContours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

                foreach (var c in darkContours)
                {
                    var r = Cv2.BoundingRect(c);
                    if (r.Width < 200 || r.Height < 180) continue;

                    double area = Cv2.ContourArea(c);
                    double fillRatio = area / Math.Max(1.0, (double)r.Width * r.Height);
                    if (fillRatio < 0.55) continue;

                    // Kiểm tra bên trong khung xám đen có >= 2 vòng tâm ngắm màu hồng sáng đặc trưng không
                    using Mat boxHsv = new Mat(hsv, r);
                    using Mat pinkMask = new Mat();
                    Cv2.InRange(boxHsv, new Scalar(150, 95, 180), new Scalar(175, 255, 255), pinkMask);
                    Cv2.FindContours(pinkMask, out OpenCvSharp.Point[][] pinkContours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

                    int pinkTargets = 0;
                    foreach (var pc in pinkContours)
                    {
                        var pr = Cv2.BoundingRect(pc);
                        if (pr.Width >= 14 && pr.Width <= 75 && pr.Height >= 14 && pr.Height <= 75)
                        {
                            double aspect = (double)pr.Width / Math.Max(1, pr.Height);
                            if (aspect >= 0.6 && aspect <= 1.6) pinkTargets++;
                        }
                    }

                    if (pinkTargets >= 2)
                    {
                        matchedDetail = $"Khung đen Captcha ({r.Width}x{r.Height}) + {pinkTargets} tâm hồng";
                        LastCaptchaReason = matchedDetail;
                        IsCaptchaDetected = true;
                        TriggerAlarm($"🚨 PHÁT HIỆN BẢNG CAPCHA (Transparent Shape Search) — {matchedDetail}!");
                        return true;
                    }
                }
            }
            catch { }

            IsCaptchaDetected = false;
            return false;
        }

        /// <summary>
        /// Kích hoạt còi hú báo động cảnh sát lớn (5 hồi kép + âm thanh hệ thống) để báo ngay lập tức!
        /// </summary>
        public void TriggerAlarm(string reason, bool forcePlay = false)
        {
            if (!forcePlay && (DateTime.Now - lastAlarmTime).TotalSeconds < 2.8) return;
            lastAlarmTime = DateTime.Now;

            OnLog?.Invoke(reason);

            Task.Run(() =>
            {
                try
                {
                    SystemSounds.Hand.Play();
                    for (int i = 0; i < 4; i++)
                    {
                        Console.Beep(1650, 180);
                        Console.Beep(2250, 220);
                        Thread.Sleep(55);
                    }
                    SystemSounds.Exclamation.Play();
                }
                catch { }
            });
        }

        /// <summary>
        /// Tự động thực hiện Buff kỹ năng định kỳ qua cổng Serial
        /// </summary>
        public bool TryExecuteAutoBuff(SerialPort? port)
        {
            if (!AutoBuffEnabled || port == null || !port.IsOpen) return false;

            double elapsedSec = (DateTime.Now - lastBuffTime).TotalSeconds;
            if (elapsedSec >= BuffIntervalSeconds)
            {
                lastBuffTime = DateTime.Now;
                OnLog?.Invoke("✨ Đang tự động Buff kỹ năng định kỳ...");

                var keys = BuffKeys.Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries);
                foreach (var k in keys)
                {
                    string keyClean = k.Trim().ToLower();
                    if (string.IsNullOrEmpty(keyClean)) continue;

                    port.WriteLine(keyClean);
                    Thread.Sleep(rand.Next(550, 800)); // Chờ cast animation
                }

                return true;
            }

            return false;
        }

        /// <summary>
        /// Kiểm tra và thực hiện Micro-AFK (nghỉ ngắn 3-6s như người thật)
        /// </summary>
        public bool TryExecuteMicroAfk(SerialPort? port)
        {
            if (!HumanizerAfkEnabled || port == null || !port.IsOpen) return false;

            if (DateTime.Now >= nextAfkTime)
            {
                int pauseMs = rand.Next(3500, 6500);
                OnLog?.Invoke($"☕ Micro-AFK: Tạm nghỉ tự nhiên {pauseMs / 1000.0:F1}s để chống bot...");

                try
                {
                    port.WriteLine("RELEASE_ALL");
                }
                catch { }

                Thread.Sleep(pauseMs);
                ScheduleNextAfk();
                return true;
            }

            return false;
        }

        /// <summary>
        /// Tạo độ trễ ngẫu nhiên theo mô hình Gaussian để các nhịp bấm không bị đều như máy
        /// </summary>
        public int GetGaussianDelay(int baseMs, int stdDevMs = 15)
        {
            double u1 = 1.0 - rand.NextDouble();
            double u2 = 1.0 - rand.NextDouble();
            double randStdNormal = Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Sin(2.0 * Math.PI * u2);
            int val = (int)(baseMs + stdDevMs * randStdNormal);
            return Math.Clamp(val, Math.Max(15, baseMs - 45), baseMs + 80);
        }
    }
}
