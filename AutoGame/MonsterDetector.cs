using OpenCvSharp;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

namespace AutoGame
{
    public class MonsterDetector
    {
        [DllImport("user32.dll")]
        private static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);

        [DllImport("user32.dll")]
        private static extern bool IsWindow(IntPtr hWnd);

        private static IntPtr cachedGameHwnd = IntPtr.Zero;
        private static DateTime lastWindowSearchTime = DateTime.MinValue;

        [StructLayout(LayoutKind.Sequential)]
        public struct RECT
        {
            public int Left;
            public int Top;
            public int Right;
            public int Bottom;
        }

        private readonly string templateDirectory;
        private readonly List<(string Name, Mat Template)> templates = new();

        public Rectangle LastGameRect { get; private set; } = new Rectangle(0, 0, 1920, 1080);

        public MonsterDetector(string templateDir)
        {
            this.templateDirectory = templateDir;
            if (!Directory.Exists(templateDirectory))
            {
                Directory.CreateDirectory(templateDirectory);
            }
            ReloadTemplates();
        }

        public static IntPtr FindGameWindow()
        {
            // Cache HWND cửa sổ game để tránh gọi Process.GetProcesses() tốn ~250-350ms mỗi lần!
            if (cachedGameHwnd != IntPtr.Zero && IsWindow(cachedGameHwnd))
            {
                return cachedGameHwnd;
            }

            if ((DateTime.Now - lastWindowSearchTime).TotalSeconds < 3.0)
            {
                return IntPtr.Zero;
            }
            lastWindowSearchTime = DateTime.Now;

            string[] knownProcesses = { "MapleStory", "Maple", "Game", "Artale", "DreamMS", "Kaizen", "MapleLegends", "MapleRoyals", "HeavenMS", "Ares", "Windia", "MapleStoryWorlds", "MSW", "Client" };
            foreach (var name in knownProcesses)
            {
                var procs = Process.GetProcessesByName(name);
                foreach (var p in procs)
                {
                    if (p.MainWindowHandle != IntPtr.Zero)
                    {
                        cachedGameHwnd = p.MainWindowHandle;
                        return cachedGameHwnd;
                    }
                }
            }

            foreach (var p in Process.GetProcesses())
            {
                try
                {
                    if (!string.IsNullOrEmpty(p.MainWindowTitle) &&
                        (p.MainWindowTitle.Contains("Maple", StringComparison.OrdinalIgnoreCase) ||
                         p.MainWindowTitle.Contains("Artale", StringComparison.OrdinalIgnoreCase) ||
                         p.MainWindowTitle.Contains("Story", StringComparison.OrdinalIgnoreCase) ||
                         p.MainWindowTitle.Contains("Worlds", StringComparison.OrdinalIgnoreCase) ||
                         p.MainWindowTitle.Contains("메이플") ||
                         p.MainWindowTitle.Contains("메이플랜드") ||
                         p.MainWindowTitle.Contains("메이플스토리")))
                    {
                        cachedGameHwnd = p.MainWindowHandle;
                        return cachedGameHwnd;
                    }
                }
                catch { }
            }

            cachedGameHwnd = IntPtr.Zero;
            return IntPtr.Zero;
        }

        public void ReloadTemplates()
        {
            foreach (var item in templates)
            {
                item.Template.Dispose();
            }
            templates.Clear();

            if (!Directory.Exists(templateDirectory)) return;

            string[] exts = { "*.png", "*.jpg", "*.bmp" };
            foreach (var ext in exts)
            {
                foreach (var file in Directory.GetFiles(templateDirectory, ext))
                {
                    try
                    {
                        Mat mat = Cv2.ImRead(file, ImreadModes.Color);
                        if (!mat.Empty())
                        {
                            templates.Add((Path.GetFileName(file), mat));
                        }
                    }
                    catch { }
                }
            }
        }

        public bool HasTemplates => templates.Count > 0;

        public Bitmap CaptureScreen()
        {
            Rectangle bounds = Screen.PrimaryScreen?.Bounds ?? new Rectangle(0, 0, 1920, 1080);
            IntPtr gameHwnd = FindGameWindow();
            if (gameHwnd != IntPtr.Zero && GetWindowRect(gameHwnd, out RECT r))
            {
                int w = r.Right - r.Left;
                int h = r.Bottom - r.Top;
                if (w > 300 && h > 200)
                {
                    bounds = new Rectangle(Math.Max(0, r.Left), Math.Max(0, r.Top), w, h);
                }
            }

            LastGameRect = bounds;
            Bitmap bmp = new Bitmap(bounds.Width, bounds.Height, PixelFormat.Format24bppRgb);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                g.CopyFromScreen(bounds.X, bounds.Y, 0, 0, bounds.Size, CopyPixelOperation.SourceCopy);
            }
            return bmp;
        }

        public static Mat BitmapToMat(Bitmap bitmap)
        {
            BitmapData bmpData = bitmap.LockBits(
                new Rectangle(0, 0, bitmap.Width, bitmap.Height),
                ImageLockMode.ReadOnly,
                PixelFormat.Format24bppRgb);
            try
            {
                using Mat temp = Mat.FromPixelData(bitmap.Height, bitmap.Width, MatType.CV_8UC3, bmpData.Scan0, bmpData.Stride);
                return temp.Clone();
            }
            finally
            {
                bitmap.UnlockBits(bmpData);
            }
        }

        public OpenCvSharp.Point? GetPlayerMinimapPosition()
        {
            if (GetPlayerMinimapPercentage(out float _, out float _, out OpenCvSharp.Point? pt))
            {
                return pt;
            }
            return null;
        }

        public MinimapRoiConfig? ActiveMinimapRoi { get; set; }

        public Rectangle GetGameWindowBounds()
        {
            Rectangle bounds = Screen.PrimaryScreen?.Bounds ?? new Rectangle(0, 0, 1920, 1080);
            IntPtr gameHwnd = FindGameWindow();
            if (gameHwnd != IntPtr.Zero && GetWindowRect(gameHwnd, out RECT r))
            {
                int w = r.Right - r.Left;
                int h = r.Bottom - r.Top;
                if (w > 300 && h > 200)
                {
                    bounds = new Rectangle(Math.Max(0, r.Left), Math.Max(0, r.Top), w, h);
                }
            }
            LastGameRect = bounds;
            return bounds;
        }

        /// <summary>
        /// Xác định tọa độ phần trăm % (X: 0..100%, Y: 0..100%) của nhân vật trên Minimap
        /// Tối ưu tốc độ cao: chỉ chụp đúng vùng nhỏ Minimap góc trên-trái (~3ms thay vì chụp toàn màn hình!).
        /// </summary>
        public bool GetPlayerMinimapPercentage(out float xPct, out float yPct, out OpenCvSharp.Point? rawPoint)
        {
            xPct = 50f;
            yPct = 50f;
            rawPoint = null;

            try
            {
                Rectangle bounds = GetGameWindowBounds();
                Rect minimapRect;
                int mapInnerX, mapInnerY, mapInnerW, mapInnerH;

                if (ActiveMinimapRoi != null && ActiveMinimapRoi.Enabled && ActiveMinimapRoi.W >= 40 && ActiveMinimapRoi.H >= 40)
                {
                    int rx = Math.Clamp(ActiveMinimapRoi.X, 0, bounds.Width - 20);
                    int ry = Math.Clamp(ActiveMinimapRoi.Y, 0, bounds.Height - 20);
                    int rw = Math.Min(ActiveMinimapRoi.W, bounds.Width - rx);
                    int rh = Math.Min(ActiveMinimapRoi.H, bounds.Height - ry);
                    minimapRect = new Rect(rx, ry, rw, rh);
                    mapInnerX = 0;
                    mapInnerY = 0;
                    mapInnerW = rw;
                    mapInnerH = rh;
                }
                else
                {
                    // Tỉ lệ khung Minimap chuẩn của MapleStory Worlds / Maple Planet (co giãn theo mọi độ phân giải 720p/1080p/2K):
                    // Bỏ hoàn toàn thanh tiêu đề phía trên (~10.5% chiều cao) và dừng trước biểu tượng ngôi sao NEW phía dưới (~28% chiều cao)!
                    int rx = Math.Max(4, (int)(bounds.Width * 0.004));
                    int ry = Math.Max(48, (int)(bounds.Height * 0.102));
                    int rw = Math.Clamp((int)(bounds.Width * 0.185), 110, Math.Max(120, bounds.Width - rx - 10));
                    int rh = Math.Clamp((int)(bounds.Height * 0.175), 75, Math.Max(80, bounds.Height - ry - 10));
                    minimapRect = new Rect(rx, ry, rw, rh);
                    mapInnerX = 0;
                    mapInnerY = 0;
                    mapInnerW = rw;
                    mapInnerH = rh;
                }

                using Bitmap mmBmp = new Bitmap(minimapRect.Width, minimapRect.Height, PixelFormat.Format24bppRgb);
                using (Graphics g = Graphics.FromImage(mmBmp))
                {
                    g.CopyFromScreen(bounds.X + minimapRect.X, bounds.Y + minimapRect.Y, 0, 0, mmBmp.Size, CopyPixelOperation.SourceCopy);
                }

                using Mat minimapMat = BitmapToMat(mmBmp);
                using Mat minimapHsv = new Mat();
                Cv2.CvtColor(minimapMat, minimapHsv, ColorConversionCodes.BGR2HSV);

                // Chuẩn màu chấm vàng nhân vật Maple Planet: H >= 24 (loại tuyệt đối chấm cam cổng dịch chuyển H=20..23)
                using Mat yellowMask = new Mat();
                Cv2.InRange(minimapHsv, new Scalar(24, 130, 165), new Scalar(38, 255, 255), yellowMask);
                Cv2.FindContours(yellowMask, out OpenCvSharp.Point[][] playerContours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

                if (playerContours.Length > 0)
                {
                    Rect? bestDot = null;
                    double bestScore = double.MaxValue;

                    foreach (var pts in playerContours)
                    {
                        var r = Cv2.BoundingRect(pts);
                        // Chấm vàng nhân vật trên minimap rất nhỏ gọn (2..12 px), loại bỏ icon vàng to
                        if (r.Width >= 2 && r.Width <= 12 && r.Height >= 2 && r.Height <= 12)
                        {
                            double aspectDiff = Math.Abs(r.Width - r.Height);
                            double sizeDiff = Math.Abs(r.Width - 5) + Math.Abs(r.Height - 5);
                            double score = aspectDiff * 2.5 + sizeDiff;

                            if (score < bestScore)
                            {
                                bestScore = score;
                                bestDot = r;
                            }
                        }
                    }

                    // Fallback nếu không khớp điều kiện chặt
                    if (!bestDot.HasValue)
                    {
                        foreach (var pts in playerContours)
                        {
                            var r = Cv2.BoundingRect(pts);
                            if (r.Width <= 18 && r.Height <= 18)
                            {
                                bestDot = r;
                                break;
                            }
                        }
                    }

                    if (bestDot.HasValue)
                    {
                        var pRect = bestDot.Value;
                        int px = pRect.X + pRect.Width / 2;
                        int py = pRect.Y + pRect.Height / 2;
                        rawPoint = new OpenCvSharp.Point(minimapRect.X + px, minimapRect.Y + py);

                        xPct = Math.Clamp(((px - mapInnerX) / (float)mapInnerW) * 100f, 0f, 100f);
                        yPct = Math.Clamp(((py - mapInnerY) / (float)mapInnerH) * 100f, 0f, 100f);
                        return true;
                    }
                }
            }
            catch { }
            return false;
        }

        /// <summary>
        /// Tìm quái thông minh:
        /// 1. Nếu có ảnh mẫu trong thư mục Templates: Dùng Template Matching trên màn hình.
        /// 2. Quét Minimap (góc trên bên trái): Nhận diện chấm đỏ quái so với chấm vàng nhân vật.
        /// 3. Quét thanh máu đỏ/cam của quái trên màn hình.
        /// </summary>
        public OpenCvSharp.Point? FindNearestMonster(out string detectionInfo)
        {
            detectionInfo = string.Empty;

            using Bitmap screenBmp = CaptureScreen();
            using Mat screenMat = BitmapToMat(screenBmp);

            int playerX = screenMat.Width / 2;
            int playerY = screenMat.Height / 2;

            // ================================================================
            // 1. NẾU CÓ ẢNH MẪU TRONG THƯ MỤC TEMPLATES -> TEMPLATE MATCHING
            // ================================================================
            if (templates.Count > 0)
            {
                OpenCvSharp.Point? bestMonster = null;
                double minDistance = double.MaxValue;
                string matchedName = "";

                foreach (var (name, tpl) in templates)
                {
                    if (screenMat.Width < tpl.Width || screenMat.Height < tpl.Height) continue;

                    using Mat result = new Mat();
                    Cv2.MatchTemplate(screenMat, tpl, result, TemplateMatchModes.CCoeffNormed);

                    Cv2.MinMaxLoc(result, out _, out double maxVal, out _, out OpenCvSharp.Point maxLoc);

                    if (maxVal >= 0.65)
                    {
                        OpenCvSharp.Point monsterCenter = new OpenCvSharp.Point(
                            maxLoc.X + tpl.Width / 2,
                            maxLoc.Y + tpl.Height / 2
                        );

                        double dist = Math.Sqrt(Math.Pow(monsterCenter.X - playerX, 2) + Math.Pow(monsterCenter.Y - playerY, 2));
                        if (dist < minDistance)
                        {
                            minDistance = dist;
                            bestMonster = monsterCenter;
                            matchedName = $"{name} ({(int)(maxVal * 100)}%)";
                        }
                    }
                }

                if (bestMonster.HasValue)
                {
                    detectionInfo = $"Phát hiện quái mẫu: {matchedName}";
                    return bestMonster;
                }
            }

            // ================================================================
            // 2. QUÉT THANH MÁU QUÁI TRÊN MÀN HÌNH CHÍNH (DẢI MÀU ĐỎ/CAM)
            // (Đã bỏ quét chấm đỏ trên Minimap vì Maple Planet / MSW chấm đỏ là UI/mái nhà/người lạ gây quái ảo!)
            // ================================================================
            using Mat hsv = new Mat();
            Cv2.CvtColor(screenMat, hsv, ColorConversionCodes.BGR2HSV);

            using Mat mask1 = new Mat();
            using Mat mask2 = new Mat();
            Cv2.InRange(hsv, new Scalar(0, 140, 140), new Scalar(10, 255, 255), mask1);
            Cv2.InRange(hsv, new Scalar(170, 140, 140), new Scalar(180, 255, 255), mask2);

            using Mat redMask = new Mat();
            Cv2.BitwiseOr(mask1, mask2, redMask);

            // Loại bỏ vùng Minimap góc trên-trái để không bắt nhầm màu đỏ của UI
            int ignoreMmW = Math.Min(360, screenMat.Width / 3);
            int ignoreMmH = Math.Min(260, screenMat.Height / 3);
            redMask[new Rect(0, 0, ignoreMmW, ignoreMmH)].SetTo(new Scalar(0));

            Cv2.FindContours(redMask, out OpenCvSharp.Point[][] contours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

            OpenCvSharp.Point? nearestBar = null;
            double shortestDist = double.MaxValue;

            foreach (var pts in contours)
            {
                Rect rect = Cv2.BoundingRect(pts);

                if (rect.Width >= 18 && rect.Width <= 150 && rect.Height >= 2 && rect.Height <= 18)
                {
                    OpenCvSharp.Point monsterPos = new OpenCvSharp.Point(rect.X + rect.Width / 2, rect.Y + rect.Height + 35);

                    if (monsterPos.Y > screenMat.Height - 120 && Math.Abs(monsterPos.X - playerX) < 150)
                        continue;

                    double dist = Math.Sqrt(Math.Pow(monsterPos.X - playerX, 2) + Math.Pow(monsterPos.Y - playerY, 2));
                    if (dist < shortestDist)
                    {
                        shortestDist = dist;
                        nearestBar = monsterPos;
                    }
                }
            }

            if (nearestBar.HasValue)
            {
                detectionInfo = $"Phát hiện thanh máu quái";
                return nearestBar;
            }

            // ================================================================
            // 4. PHÁT HIỆN QUÁI DI CHUYỂN / THỞ QUA FRAME DIFFERENCE (CHUYỂN ĐỘNG)
            // ================================================================
            var motionMonster = DetectMonsterByMotion(screenMat, playerX, playerY);
            if (motionMonster.HasValue)
            {
                detectionInfo = "Phát hiện quái chuyển động";
                return motionMonster;
            }

            detectionInfo = "Không thấy quái xung quanh";
            return null;
        }

        private Mat? previousFrame = null;

        public OpenCvSharp.Point? DetectMonsterByMotion(Mat currentScreen, int playerX, int playerY)
        {
            try
            {
                using Mat grayCurrent = new Mat();
                Cv2.CvtColor(currentScreen, grayCurrent, ColorConversionCodes.BGR2GRAY);
                Cv2.GaussianBlur(grayCurrent, grayCurrent, new OpenCvSharp.Size(5, 5), 0);

                if (previousFrame == null || previousFrame.Size() != grayCurrent.Size())
                {
                    previousFrame?.Dispose();
                    previousFrame = grayCurrent.Clone();
                    return null;
                }

                using Mat diff = new Mat();
                Cv2.Absdiff(previousFrame, grayCurrent, diff);

                previousFrame.Dispose();
                previousFrame = grayCurrent.Clone();

                using Mat thresh = new Mat();
                Cv2.Threshold(diff, thresh, 25, 255, ThresholdTypes.Binary);
                using Mat kernel = Cv2.GetStructuringElement(MorphShapes.Rect, new OpenCvSharp.Size(5, 5));
                Cv2.Dilate(thresh, thresh, kernel);

                // Loại trừ vùng nhân vật ở giữa màn hình (playerX, playerY)
                int pR = 75;
                int pX1 = Math.Max(0, playerX - pR);
                int pY1 = Math.Max(0, playerY - 95);
                int pW = Math.Min(pR * 2, currentScreen.Width - pX1);
                int pH = Math.Min(170, currentScreen.Height - pY1);
                if (pW > 0 && pH > 0)
                {
                    thresh[new Rect(pX1, pY1, pW, pH)].SetTo(new Scalar(0));
                }

                // Loại trừ thanh UI đáy màn hình (90px)
                int bottomH = 90;
                if (currentScreen.Height > bottomH)
                {
                    thresh[new Rect(0, currentScreen.Height - bottomH, currentScreen.Width, bottomH)].SetTo(new Scalar(0));
                }

                // Loại trừ Minimap ở góc trên trái
                int mmW = Math.Min(350, currentScreen.Width / 3);
                int mmH = Math.Min(250, currentScreen.Height / 3);
                thresh[new Rect(0, 0, mmW, mmH)].SetTo(new Scalar(0));

                Cv2.FindContours(thresh, out OpenCvSharp.Point[][] contours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);

                OpenCvSharp.Point? bestMonster = null;
                double minDistance = double.MaxValue;

                foreach (var pts in contours)
                {
                    Rect r = Cv2.BoundingRect(pts);
                    if (r.Width >= 16 && r.Height >= 16 && r.Width <= 350 && r.Height <= 350)
                    {
                        OpenCvSharp.Point center = new OpenCvSharp.Point(r.X + r.Width / 2, r.Y + r.Height / 2);
                        double dist = Math.Sqrt(Math.Pow(center.X - playerX, 2) + Math.Pow(center.Y - playerY, 2));

                        if (dist > 70 && dist < minDistance)
                        {
                            minDistance = dist;
                            bestMonster = center;
                        }
                    }
                }

                return bestMonster;
            }
            catch
            {
                return null;
            }
        }
    }
}
