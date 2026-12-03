namespace AutoGame
{
    public class TrajectorySample
    {
        public DateTime Timestamp { get; set; }
        public float X { get; set; }
        public float Y { get; set; }
        public bool UpHeld { get; set; }
        public bool DownHeld { get; set; }
        public bool LeftHeld { get; set; }
        public bool RightHeld { get; set; }
    }

    /// <summary>
    /// Bộ thuật toán Tự Học Bản Đồ (Auto-Learn):
    /// Tự động phân tích quỹ đạo chấm vàng Minimap khi người chơi chạy tay quanh map
    /// để trích xuất Bục đứng (Platforms), Thang/Dây leo (LaddersAndRopes) và Điểm nhảy rơi (DropX).
    /// </summary>
    public class MapAutoLearner
    {
        private readonly List<TrajectorySample> samples = new();

        public int SampleCount => samples.Count;

        public void Reset()
        {
            samples.Clear();
        }

        public void AddSample(float xPct, float yPct, bool upHeld, bool downHeld, bool leftHeld, bool rightHeld)
        {
            samples.Add(new TrajectorySample
            {
                Timestamp = DateTime.Now,
                X = xPct,
                Y = yPct,
                UpHeld = upHeld,
                DownHeld = downHeld,
                LeftHeld = leftHeld,
                RightHeld = rightHeld
            });
        }

        /// <summary>
        /// Phân tích toàn bộ mẫu đã thu thập để dựng thành MapProfile hoàn chỉnh
        /// </summary>
        public MapProfile BuildProfile(string profileName, bool preferClimbDownDefault = false)
        {
            var profile = new MapProfile
            {
                Name = string.IsNullOrWhiteSpace(profileName) ? "Map Tự Học" : profileName,
                FarmMode = "VERTICAL_CYCLE",
                EdgeMargin = 2.5f
            };

            if (samples.Count < 6)
            {
                return profile;
            }

            // =========================================================================
            // BƯỚC 1: LỌC CÁC ĐIỂM ĐỨNG/ĐI TRÊN MẶT BỤC (KHÔNG ĐANG LEO DÂY / NHẢY RƠI)
            // =========================================================================
            var groundPoints = new List<TrajectorySample>();
            for (int i = 1; i < samples.Count - 1; i++)
            {
                var prev = samples[i - 1];
                var cur = samples[i];
                var next = samples[i + 1];

                // Bỏ qua lúc đang giữ UP/DOWN leo dây
                if (cur.UpHeld || cur.DownHeld) continue;

                // Độ cao Y ổn định quanh điểm này (không đang nhảy lên hoặc rơi tự do)
                if (Math.Abs(cur.Y - prev.Y) <= 2.2f && Math.Abs(next.Y - cur.Y) <= 2.2f)
                {
                    groundPoints.Add(cur);
                }
            }

            if (groundPoints.Count == 0)
            {
                groundPoints.AddRange(samples);
            }

            // =========================================================================
            // BƯỚC 2: PHÂN CỤM THEO ĐỘ CAO Y THÀNH CÁC TẦNG (TIERS)
            // =========================================================================
            var yClusters = new List<List<TrajectorySample>>();
            foreach (var pt in groundPoints.OrderBy(p => p.Y))
            {
                var matched = yClusters.FirstOrDefault(c => Math.Abs(c.Average(p => p.Y) - pt.Y) <= 5.5f);
                if (matched != null)
                {
                    matched.Add(pt);
                }
                else
                {
                    yClusters.Add(new List<TrajectorySample> { pt });
                }
            }

            // Loại bỏ các cụm nhiễu quá ít mẫu (< 3 mẫu) nếu đã có cụm chính
            var validClusters = yClusters.Where(c => c.Count >= 3).ToList();
            if (validClusters.Count == 0) validClusters = yClusters;

            // Sắp xếp từ ĐÁY (Y lớn nhất = Tầng 1) lên ĐỈNH (Y nhỏ nhất = Tầng cao nhất)
            validClusters = validClusters.OrderByDescending(c => c.Average(p => p.Y)).ToList();

            for (int tierIdx = 0; tierIdx < validClusters.Count; tierIdx++)
            {
                int tier = tierIdx + 1;
                var cluster = validClusters[tierIdx].OrderBy(p => p.X).ToList();

                // Tách thành nhiều bục cùng tầng nếu có khoảng hở X > 16%
                var subPlats = new List<List<TrajectorySample>>();
                var currentSub = new List<TrajectorySample> { cluster[0] };
                for (int k = 1; k < cluster.Count; k++)
                {
                    if (cluster[k].X - cluster[k - 1].X > 16.0f)
                    {
                        subPlats.Add(currentSub);
                        currentSub = new List<TrajectorySample> { cluster[k] };
                    }
                    else
                    {
                        currentSub.Add(cluster[k]);
                    }
                }
                subPlats.Add(currentSub);

                for (int sIdx = 0; sIdx < subPlats.Count; sIdx++)
                {
                    var sp = subPlats[sIdx];
                    if (sp.Count < 2 && subPlats.Count > 1) continue;

                    float x1 = sp.Min(p => p.X);
                    float x2 = sp.Max(p => p.X);
                    // Tránh bục quá hẹp do chỉ đứng 1 chỗ
                    if (x2 - x1 < 4.0f)
                    {
                        x1 = Math.Max(3f, x1 - 3f);
                        x2 = Math.Min(97f, x2 + 3f);
                    }

                    // Tính Y trung vị để loại bỏ nhiễu nhảy nhỏ
                    var sortedY = sp.Select(p => p.Y).OrderBy(v => v).ToList();
                    float medianY = sortedY[sortedY.Count / 2];

                    // Kiểm tra xem bục có bị dốc không
                    var leftPts = sp.Take(Math.Max(1, sp.Count / 4)).ToList();
                    var rightPts = sp.Skip(Math.Max(0, sp.Count - Math.Max(1, sp.Count / 4))).ToList();
                    float yLeft = leftPts.Average(p => p.Y);
                    float yRight = rightPts.Average(p => p.Y);
                    bool isSloped = Math.Abs(yLeft - yRight) >= 4.5f && (x2 - x1) >= 15f;

                    string suffix = subPlats.Count > 1 ? $" ({(sIdx == 0 ? "Trái" : sIdx == subPlats.Count - 1 ? "Phải" : $"Giữa {sIdx}")})" : "";
                    profile.Platforms.Add(new PlatformInfo
                    {
                        Id = $"T{tier}_{sIdx + 1}",
                        Name = $"Tầng {tier}{suffix}",
                        X1 = (float)Math.Round(x1, 1),
                        X2 = (float)Math.Round(x2, 1),
                        Y = (float)Math.Round(medianY, 1),
                        YLeft = isSloped ? (float)Math.Round(yLeft, 1) : null,
                        YRight = isSloped ? (float)Math.Round(yRight, 1) : null,
                        Tier = tier,
                        Narrow = (x2 - x1) < 14f,
                        DropDir = preferClimbDownDefault ? "CLIMB_DOWN" : "DOWN"
                    });
                }
            }

            // =========================================================================
            // BƯỚC 3: PHÁT HIỆN TỰ ĐỘNG CÁC ĐOẠN LEO THANG / DÂY & ĐIỂM NHẢY RƠI
            // =========================================================================
            var rawRopes = new List<LadderOrRopeInfo>();
            var dropEvents = new List<(float X, float StartY, float EndY)>();

            int iIdx = 0;
            while (iIdx < samples.Count - 2)
            {
                // Tìm điểm bắt đầu đoạn chuyển động dọc (X gần như đứng yên trong khi Y thay đổi)
                int jIdx = iIdx + 1;
                float minX = samples[iIdx].X;
                float maxX = samples[iIdx].X;
                int upCount = samples[iIdx].UpHeld ? 1 : 0;
                int downCount = samples[iIdx].DownHeld ? 1 : 0;

                while (jIdx < samples.Count)
                {
                    float nx = samples[jIdx].X;
                    float candMinX = Math.Min(minX, nx);
                    float candMaxX = Math.Max(maxX, nx);

                    // Khi đang bám dây/thang, X hầu như không đổi (<= 4.2%)
                    if (candMaxX - candMinX > 4.2f)
                        break;

                    // Kiểm tra xem có phải đứng im quá lâu (> 1.2s mà Y không đổi)
                    if (jIdx > iIdx + 6 && Math.Abs(samples[jIdx].Y - samples[jIdx - 5].Y) < 1.2f)
                        break;

                    minX = candMinX;
                    maxX = candMaxX;
                    if (samples[jIdx].UpHeld) upCount++;
                    if (samples[jIdx].DownHeld) downCount++;
                    jIdx++;
                }

                int endIdx = jIdx - 1;
                if (endIdx > iIdx + 2)
                {
                    var segStart = samples[iIdx];
                    var segEnd = samples[endIdx];
                    float dy = segEnd.Y - segStart.Y; // < 0 là đi LÊN, > 0 là đi XUỐNG
                    double durSec = (segEnd.Timestamp - segStart.Timestamp).TotalSeconds;

                    if (Math.Abs(dy) >= 9.0f)
                    {
                        float avgX = samples.Skip(iIdx).Take(endIdx - iIdx + 1).Average(s => s.X);
                        float yTop = Math.Min(segStart.Y, segEnd.Y);
                        float yBot = Math.Max(segStart.Y, segEnd.Y);

                        bool climbedUp = dy < -9.0f && (upCount >= 2 || durSec >= 0.75);
                        bool climbedDown = dy > 9.0f && (downCount >= 2 && durSec >= 0.65);
                        bool jumpedDown = dy > 9.0f && !climbedDown;

                        if (climbedUp || climbedDown)
                        {
                            int fromTier = FindNearestTier(profile, avgX, yBot);
                            int toTier = FindNearestTier(profile, avgX, yTop);
                            if (toTier <= fromTier) toTier = fromTier + 1;

                            // Kiểm tra hướng di chuyển ngay sau khi lên tới đỉnh dây để đoán ExitSide
                            string exitSide = "NONE";
                            if (climbedUp && endIdx + 4 < samples.Count)
                            {
                                float afterDx = samples[endIdx + 4].X - segEnd.X;
                                if (afterDx > 4.0f) exitSide = "RIGHT";
                                else if (afterDx < -4.0f) exitSide = "LEFT";
                            }

                            rawRopes.Add(new LadderOrRopeInfo
                            {
                                Name = $"Dây T{fromTier} <-> T{toTier} (X={avgX:F1}%)",
                                X = (float)Math.Round(avgX, 1),
                                YTop = (float)Math.Round(yTop, 1),
                                YBot = (float)Math.Round(yBot, 1),
                                FromTier = fromTier,
                                ToTier = toTier,
                                ExitSide = exitSide,
                                UpSeconds = (float)Math.Round(Math.Clamp(durSec, 1.4, 5.5), 1),
                                CanClimbDown = true,
                                PreferClimbDown = climbedDown || preferClimbDownDefault
                            });

                            iIdx = endIdx;
                            continue;
                        }
                        else if (jumpedDown)
                        {
                            dropEvents.Add((avgX, segStart.Y, segEnd.Y));
                            iIdx = endIdx;
                            continue;
                        }
                    }
                }

                iIdx++;
            }

            // Gộp các dây trùng tọa độ X (trong phạm vi ±5.0% và cùng cặp tầng)
            foreach (var rope in rawRopes)
            {
                var existing = profile.LaddersAndRopes.FirstOrDefault(r =>
                    Math.Abs(r.X - rope.X) <= 5.0f &&
                    r.FromTier == rope.FromTier &&
                    r.ToTier == rope.ToTier);

                if (existing != null)
                {
                    existing.X = (float)Math.Round((existing.X + rope.X) / 2f, 1);
                    existing.YTop = Math.Min(existing.YTop, rope.YTop);
                    existing.YBot = Math.Max(existing.YBot, rope.YBot);
                    existing.UpSeconds = (float)Math.Round(Math.Max(existing.UpSeconds, rope.UpSeconds), 1);
                    if (rope.PreferClimbDown) existing.PreferClimbDown = true;
                    if (existing.ExitSide == "NONE" && rope.ExitSide != "NONE") existing.ExitSide = rope.ExitSide;
                    existing.Name = $"Dây T{existing.FromTier} <-> T{existing.ToTier} (X={existing.X:F1}%)";
                }
                else
                {
                    profile.LaddersAndRopes.Add(rope);
                }
            }

            // Gán DropX tự động cho các bục trên cao dựa trên sự kiện nhảy tụt đã quan sát
            foreach (var drop in dropEvents)
            {
                int startTier = FindNearestTier(profile, drop.X, drop.StartY);
                var plat = profile.Platforms.FirstOrDefault(p => p.Tier == startTier && drop.X >= p.X1 - 5f && drop.X <= p.X2 + 5f);
                if (plat != null && !plat.DropX.HasValue)
                {
                    plat.DropX = (float)Math.Round(drop.X, 1);
                }
            }

            // Sắp xếp gọn gàng: Bục từ tầng cao xuống đáy, Dây từ tầng đáy lên cao
            profile.Platforms = profile.Platforms.OrderByDescending(p => p.Tier).ThenBy(p => p.X1).ToList();
            profile.LaddersAndRopes = profile.LaddersAndRopes.OrderBy(r => r.FromTier).ThenBy(r => r.X).ToList();

            return profile;
        }

        private static int FindNearestTier(MapProfile profile, float xPct, float yPct)
        {
            if (profile.Platforms.Count == 0) return 1;

            PlatformInfo? best = null;
            float bestDist = float.MaxValue;
            foreach (var p in profile.Platforms)
            {
                float dy = Math.Abs(p.GetYAtX(xPct) - yPct);
                if (dy < bestDist)
                {
                    bestDist = dy;
                    best = p;
                }
            }
            return best?.Tier ?? 1;
        }
    }
}
