using OpenCvSharp;
using System.IO.Ports;
using System.Media;

namespace AutoGame
{
    public class SafetyRadar
    {
        private readonly Random rand = new();

        // 1. Cấu hình Buff định kỳ
        public bool AutoBuffEnabled { get; set; } = true;
        public string BuffKeys { get; set; } = "s"; // Có thể là "s,d" hoặc "f1,f2"
        public int BuffIntervalSeconds { get; set; } = 120;
        private DateTime lastBuffTime = DateTime.MinValue;

        // 2. Cấu hình Micro-AFK mô phỏng người thật
        public bool HumanizerAfkEnabled { get; set; } = true;
        private DateTime nextAfkTime = DateTime.Now.AddMinutes(7);

        // 3. Cấu hình Captcha & Lie Detector
        public bool CaptchaAlarmEnabled { get; set; } = false;
        public bool IsCaptchaDetected { get; private set; } = false;
        private int consecutiveCaptchaHits = 0;
        private DateTime lastAlarmTime = DateTime.MinValue;

        public event Action<string>? OnLog;

        public SafetyRadar()
        {
            // Lần buff đầu tiên sau 10 giây chạy
            lastBuffTime = DateTime.Now.AddSeconds(-BuffIntervalSeconds + 10);
            ScheduleNextAfk();
        }

        private void ScheduleNextAfk()
        {
            // Nghỉ sau mỗi 6 đến 11 phút ngẫu nhiên
            nextAfkTime = DateTime.Now.AddMinutes(rand.Next(6, 12));
        }

        /// <summary>
        /// Quét phát hiện khung Captcha / Lie Detector thực thụ ở trung tâm màn hình
        /// (Chỉ báo khi bắt được hình chữ nhật đặc chuẩn UI liên tiếp >= 4 khung hình để tránh báo giả do nền map)
        /// </summary>
        public bool CheckCaptcha(Mat screenMat)
        {
            if (!CaptchaAlarmEnabled || screenMat.Empty())
            {
                consecutiveCaptchaHits = 0;
                IsCaptchaDetected = false;
                return false;
            }

            try
            {
                int cropW = (int)(screenMat.Width * 0.42);
                int cropH = (int)(screenMat.Height * 0.42);
                int cropX = (screenMat.Width - cropW) / 2;
                int cropY = (screenMat.Height - cropH) / 2;

                Rect centerRect = new Rect(cropX, cropY, cropW, cropH);
                using Mat centerMat = new Mat(screenMat, centerRect);

                // Hộp thoại Captcha MapleStory có nền màu xám/trắng nhạt độ bão hòa thấp (S < 35, V > 190)
                using Mat hsv = new Mat();
                Cv2.CvtColor(centerMat, hsv, ColorConversionCodes.BGR2HSV);
                using Mat panelMask = new Mat();
                Cv2.InRange(hsv, new Scalar(0, 0, 195), new Scalar(180, 35, 255), panelMask);

                Cv2.FindContours(panelMask, out OpenCvSharp.Point[][] contours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

                bool foundDialog = false;
                foreach (var c in contours)
                {
                    double area = Cv2.ContourArea(c);
                    if (area < 18000 || area > 140000) continue;

                    var r = Cv2.BoundingRect(c);
                    double rectArea = r.Width * r.Height;
                    double fillRatio = area / Math.Max(1.0, rectArea);
                    double aspect = (double)r.Width / Math.Max(1, r.Height);

                    // Chỉ nhận hình chữ nhật đặc sắc nét (độ lấp đầy > 82%, tỉ lệ chuẩn hộp thoại)
                    if (fillRatio >= 0.82 && r.Width >= 180 && r.Width <= 460 && r.Height >= 110 && r.Height <= 340 && aspect >= 1.0 && aspect <= 2.3)
                    {
                        foundDialog = true;
                        break;
                    }
                }

                if (foundDialog)
                {
                    consecutiveCaptchaHits++;
                    if (consecutiveCaptchaHits >= 4)
                    {
                        IsCaptchaDetected = true;
                        TriggerAlarm("⚠️ CẢNH BÁO: Phát hiện khung hộp thoại / Captcha ở giữa màn hình!");
                        return true;
                    }
                    return false;
                }
            }
            catch { }

            consecutiveCaptchaHits = 0;
            IsCaptchaDetected = false;
            return false;
        }

        /// <summary>
        /// Kích hoạt còi hú báo động âm thanh khẩn cấp
        /// </summary>
        public void TriggerAlarm(string reason)
        {
            if ((DateTime.Now - lastAlarmTime).TotalSeconds < 3) return;
            lastAlarmTime = DateTime.Now;

            OnLog?.Invoke($"[CÒI HÚ] {reason}");

            Task.Run(() =>
            {
                try
                {
                    SystemSounds.Exclamation.Play();
                    for (int i = 0; i < 3; i++)
                    {
                        Console.Beep(1400, 200);
                        Console.Beep(1800, 300);
                        Thread.Sleep(100);
                    }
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
