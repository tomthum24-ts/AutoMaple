using OpenCvSharp;
using System.IO.Ports;

namespace AutoGame
{
    public class MonsterTarget
    {
        public OpenCvSharp.Point Position { get; set; }
        public int Dx { get; set; }
        public int Dy { get; set; }
        public double Distance { get; set; }
        public bool IsSameFloor { get; set; }
        public string Info { get; set; } = string.Empty;
    }

    public class CombatKitingEngine
    {
        private readonly Random rand = new();

        public float MinAttackDistPx { get; set; } = 120f;  // Dưới cự ly này quái áp sát -> phải né (Kite)
        public float MaxAttackDistPx { get; set; } = 360f;  // Tầm ném ngọt của chiêu W (120px - 360px)
        public string AttackKey { get; set; } = "w";
        public string JumpKey { get; set; } = "e";

        // Khóa mục tiêu (Target Locking) để tránh nhân vật bị co giật qua lại giữa 2 quái
        public OpenCvSharp.Point? LockedTarget => lockedTarget;
        private OpenCvSharp.Point? lockedTarget;
        private DateTime lockedTargetTime = DateTime.MinValue;

        // Quản lý tầng và hướng tuần tra đa tầng (1 -> 2 -> 3 -> 2 -> 1...)
        public int CurrentTier { get; set; } = 1;
        public int CycleDirection { get; set; } = 1; // +1: Đang leo LÊN, -1: Đang đi XUỐNG
        public int PatrolDir { get; set; } = 0;      // 0: Phải, 1: Trái
        private DateTime tierStartTime = DateTime.Now;

        public event Action<string>? OnLog;

        public void ResetTarget()
        {
            lockedTarget = null;
            lockedTargetTime = DateTime.MinValue;
        }

        /// <summary>
        /// Thực hiện chiến thuật Kiting (Giữ khoảng cách ném chiêu W) như trong source python
        /// </summary>
        public bool ExecuteCombatStep(
            SerialPort port,
            OpenCvSharp.Point monsterPos,
            int playerX,
            int playerY,
            float playerMinimapXPct,
            float safeMinX,
            float safeMaxX,
            string monsterInfo = "")
        {
            lockedTarget = monsterPos;
            lockedTargetTime = DateTime.Now;

            int dx = monsterPos.X - playerX;
            int dy = monsterPos.Y - playerY;
            double dist = Math.Sqrt(dx * dx + dy * dy);

            // Kiểm tra quái cùng tầng: độ lệch trục Y không quá lớn (|dy| <= 65px)
            bool isSameFloor = Math.Abs(dy) <= 65;

            string mobDir = dx >= 0 ? "RIGHT" : "LEFT";
            string awayDir = dx >= 0 ? "LEFT" : "RIGHT";

            // =========================================================================
            // 1. QUÁI ÁP SÁT (< MinAttackDistPx) -> CHIẾN THUẬT KITING NÉ LÙI RA XA
            // =========================================================================
            if (dist < MinAttackDistPx && isSameFloor)
            {
                OnLog?.Invoke($"⚡ Quái áp sát {dist:F0}px ({mobDir}) -> KITING lùi sang {awayDir} để lấy tầm ném!");

                bool canRetreatAway = (awayDir == "LEFT" && playerMinimapXPct > safeMinX + 5f) ||
                                      (awayDir == "RIGHT" && playerMinimapXPct < safeMaxX - 5f);

                string retreatDir = canRetreatAway ? awayDir : mobDir;

                port.WriteLine($"JUMP_{retreatDir}");
                Thread.Sleep(rand.Next(240, 320));

                port.WriteLine(mobDir);
                Thread.Sleep(45);

                OnLog?.Invoke($"🎯 Sau khi Kiting -> Xả chiêu [{AttackKey}] 3 lần liên thanh!");
                BurstAttack(port, AttackKey, 3);
                return true;
            }

            // =========================================================================
            // 2. QUÁI Ở TẦM NGỌT (MinAttackDistPx <= dist <= MaxAttackDistPx) -> ĐỨNG XẢ CHIÊU W
            // =========================================================================
            if (dist <= MaxAttackDistPx && isSameFloor)
            {
                port.WriteLine(mobDir);
                Thread.Sleep(45);

                OnLog?.Invoke($"🎯 Quái trong tầm ngọt {dist:F0}px ({mobDir}) -> Xả chiêu [{AttackKey}] 3 lần!");
                BurstAttack(port, AttackKey, rand.Next(2, 4));
                return true;
            }

            // =========================================================================
            // 3. QUÁI Ở XA (> MaxAttackDistPx) -> TIẾP CẬN VÀO TÂM TẦM NGỌT (~240px)
            // =========================================================================
            if (isSameFloor)
            {
                bool canMove = (mobDir == "LEFT" && playerMinimapXPct > safeMinX) ||
                               (mobDir == "RIGHT" && playerMinimapXPct < safeMaxX);

                if (!canMove)
                {
                    port.WriteLine(mobDir);
                    Thread.Sleep(45);
                    OnLog?.Invoke($"🛑 Sát mép bục ({playerMinimapXPct:F1}%) -> Đứng tại chỗ xả chiêu [{AttackKey}]!");
                    BurstAttack(port, AttackKey, 3);
                    return true;
                }

                if (dist > 380)
                {
                    OnLog?.Invoke($"Quái ở xa ({dist:F0}px) -> Nhảy lướt JUMP_{mobDir} tiếp cận...");
                    port.WriteLine($"JUMP_{mobDir}");
                    Thread.Sleep(rand.Next(220, 300));
                }
                else
                {
                    OnLog?.Invoke($"Quái ở cự ly vừa ({dist:F0}px) -> Tiến tới {mobDir}...");
                    for (int s = 0; s < 3; s++)
                    {
                        port.WriteLine(mobDir);
                        Thread.Sleep(60);
                    }
                }

                port.WriteLine(mobDir);
                Thread.Sleep(40);
                BurstAttack(port, AttackKey, 2);
                return true;
            }

            return false;
        }

        /// <summary>
        /// Xả chiêu tấn công W liên thanh bằng phím đơn (tương thích 100% Arduino của bạn, KHÔNG dùng _DOWN/_UP)
        /// </summary>
        public void BurstAttack(SerialPort port, string key, int hits)
        {
            if (string.IsNullOrEmpty(key)) key = "w";
            string kLower = key.ToLower();

            for (int i = 0; i < hits; i++)
            {
                port.WriteLine(kLower);
                Thread.Sleep(rand.Next(135, 185));
            }
        }

        /// <summary>
        /// Di chuyển nhân vật tới đúng tọa độ targetX (% Minimap) với sai số ±tolerancePct
        /// </summary>
        private bool AlignToX(
            SerialPort port,
            MonsterDetector? detector,
            float targetX,
            ref float currentX,
            ref float currentY,
            Func<bool> isCancelled,
            float tolerancePct = 2.2f,
            int maxAttempts = 12)
        {
            for (int attempt = 0; attempt < maxAttempts; attempt++)
            {
                if (isCancelled()) return false;

                if (detector != null && detector.GetPlayerMinimapPercentage(out float nx, out float ny, out _))
                {
                    currentX = nx;
                    currentY = ny;
                }

                float dx = targetX - currentX;
                if (Math.Abs(dx) <= tolerancePct)
                {
                    return true;
                }

                string dir = dx > 0 ? "RIGHT" : "LEFT";
                if (Math.Abs(dx) > 10.0f)
                {
                    port.WriteLine($"JUMP_{dir}");
                    Thread.Sleep(rand.Next(220, 300));
                }
                else
                {
                    int taps = Math.Clamp((int)(Math.Abs(dx) / 1.5f), 1, 5);
                    for (int t = 0; t < taps; t++)
                    {
                        if (isCancelled()) return false;
                        port.WriteLine(dir);
                        Thread.Sleep(65);
                    }
                }
            }

            return Math.Abs(targetX - currentX) <= tolerancePct + 2.5f;
        }

        /// <summary>
        /// Bám thang/dây và TRÈO LÊN theo tọa độ Minimap thời gian thực (tự nhích nếu bấm hụt dây)
        /// </summary>
        private bool ClimbLadderUp(
            SerialPort port,
            MonsterDetector? detector,
            LadderOrRopeInfo ladder,
            float currentX,
            float currentY,
            Func<bool> isCancelled)
        {
            OnLog?.Invoke($"🧗 [Trèo LÊN] Căn vị trí tới '{ladder.Name}' (X={ladder.X:F1}%)...");
            if (!AlignToX(port, detector, ladder.X, ref currentX, ref currentY, isCancelled, tolerancePct: 2.2f))
            {
                OnLog?.Invoke($"⚠️ Không căn được sát chân thang X={ladder.X:F1}% (đang ở {currentX:F1}%).");
                return false;
            }

            float startY = currentY;
            int maxClimbMs = (int)((ladder.UpSeconds + 1.8f) * 1000);

            for (int grabTry = 0; grabTry < 3; grabTry++)
            {
                if (isCancelled()) return false;

                OnLog?.Invoke($"🪜 [Trèo LÊN] Bám dây '{ladder.Name}' (thử {grabTry + 1}/3)...");
                port.WriteLine("JUMP_UP");
                Thread.Sleep(100);

                bool climbed = false;
                var sw = System.Diagnostics.Stopwatch.StartNew();
                bool checkedGrab = false;

                while (sw.ElapsedMilliseconds < maxClimbMs)
                {
                    if (isCancelled()) return false;
                    port.WriteLine("UP");
                    Thread.Sleep(65);

                    if (detector != null && detector.GetPlayerMinimapPercentage(out float nx, out float ny, out _))
                    {
                        currentX = nx;
                        currentY = ny;

                        if (currentY <= ladder.YTop + 2.5f)
                        {
                            climbed = true;
                            break;
                        }

                        if (!checkedGrab && sw.ElapsedMilliseconds >= 750)
                        {
                            checkedGrab = true;
                            if (startY - currentY < 2.5f) break;
                        }
                    }
                }

                if (climbed || (startY - currentY >= 8.0f))
                {
                    string exitDir = (ladder.ExitSide ?? "NONE").Trim().ToUpper();
                    if (exitDir == "LEFT" || exitDir == "RIGHT")
                    {
                        port.WriteLine($"JUMP_{exitDir}");
                        Thread.Sleep(rand.Next(240, 320));
                    }

                    CurrentTier = ladder.ToTier;
                    tierStartTime = DateTime.Now;
                    OnLog?.Invoke($"✅ Đã trèo LÊN Tầng {CurrentTier} thành công (Y={currentY:F1}%)!");
                    return true;
                }

                string nudgeDir = (grabTry % 2 == 0) ? "RIGHT" : "LEFT";
                OnLog?.Invoke($"↔️ Hụt dây, nhích nhẹ sang {nudgeDir} rồi bám lại...");
                port.WriteLine(nudgeDir);
                Thread.Sleep(70);
                port.WriteLine(nudgeDir);
                Thread.Sleep(70);
            }

            return false;
        }

        /// <summary>
        /// Bám thang/dây từ trên đỉnh và TRÈO XUỐNG bằng phím DOWN
        /// </summary>
        private bool ClimbLadderDown(
            SerialPort port,
            MonsterDetector? detector,
            LadderOrRopeInfo ladder,
            float currentX,
            float currentY,
            Func<bool> isCancelled)
        {
            OnLog?.Invoke($"⬇️ [Trèo XUỐNG] Căn vị trí tới đỉnh dây '{ladder.Name}' (X={ladder.X:F1}%)...");
            if (!AlignToX(port, detector, ladder.X, ref currentX, ref currentY, isCancelled, tolerancePct: 2.2f))
            {
                OnLog?.Invoke($"⚠️ Không căn được đỉnh dây X={ladder.X:F1}% (đang ở {currentX:F1}%).");
                return false;
            }

            float startY = currentY;
            int maxClimbMs = (int)((ladder.UpSeconds + 1.8f) * 1000);

            for (int grabTry = 0; grabTry < 3; grabTry++)
            {
                if (isCancelled()) return false;

                OnLog?.Invoke($"🪜 [Trèo XUỐNG] Bám dây tụt xuống (thử {grabTry + 1}/3)...");

                bool descended = false;
                var sw = System.Diagnostics.Stopwatch.StartNew();
                bool checkedGrab = false;

                while (sw.ElapsedMilliseconds < maxClimbMs)
                {
                    if (isCancelled()) return false;
                    port.WriteLine("DOWN");
                    Thread.Sleep(65);

                    if (detector != null && detector.GetPlayerMinimapPercentage(out float nx, out float ny, out _))
                    {
                        currentX = nx;
                        currentY = ny;

                        if (currentY >= ladder.YBot - 3.5f)
                        {
                            descended = true;
                            break;
                        }

                        if (!checkedGrab && sw.ElapsedMilliseconds >= 750)
                        {
                            checkedGrab = true;
                            if (currentY - startY < 2.5f) break;
                        }
                    }
                }

                if (descended || (currentY - startY >= 8.0f))
                {
                    CurrentTier = Math.Min(ladder.FromTier, ladder.ToTier);
                    tierStartTime = DateTime.Now;
                    OnLog?.Invoke($"✅ Đã trèo dây XUỐNG Tầng {CurrentTier} thành công (Y={currentY:F1}%)!");
                    return true;
                }

                string nudgeDir = (grabTry % 2 == 0) ? "RIGHT" : "LEFT";
                OnLog?.Invoke($"↔️ Chưa bám được đỉnh dây, nhích nhẹ sang {nudgeDir}...");
                port.WriteLine(nudgeDir);
                Thread.Sleep(70);
                port.WriteLine(nudgeDir);
                Thread.Sleep(70);
            }

            return false;
        }

        /// <summary>
        /// Tìm thang/dây nối từ Tầng 1 lên Tầng 2 gần nhất và trèo lên lại Tầng 2
        /// (Dùng sau mỗi lượt xuống Tầng 1 nhặt đồ trong chế độ HaiTac_Tang2_NhatDo)
        /// </summary>
        public bool ReturnToTier2(
            SerialPort port,
            MapProfile profile,
            MonsterDetector? detector,
            Func<bool> isCancelled)
        {
            float curX = 50f, curY = 84f;
            bool hasMm = detector != null && detector.GetPlayerMinimapPercentage(out curX, out curY, out _);

            // Xác định cao độ Y mục tiêu của Tầng 2
            var t2Plat = profile.Platforms.FirstOrDefault(p => p.Tier == 2);
            float t2TargetY = t2Plat?.Y ?? 55f;

            // Nếu đã đang ở Tầng 2 sẵn rồi thì không cần leo nữa
            if (hasMm && curY <= t2TargetY + 6.0f)
            {
                CurrentTier = 2;
                return true;
            }

            // Lấy tất cả các dây nối T1 -> T2, ưu tiên dây gần vị trí hiện tại nhất
            var laddersT1ToT2 = profile.LaddersAndRopes
                .Where(r => r.FromTier == 1 && r.ToTier >= 2)
                .OrderBy(r => Math.Abs(r.X - curX))
                .ToList();

            foreach (var ladder in laddersT1ToT2)
            {
                if (isCancelled()) return false;

                if (detector != null && detector.GetPlayerMinimapPercentage(out float nx, out float ny, out _))
                {
                    curX = nx;
                    curY = ny;
                    if (curY <= t2TargetY + 6.0f)
                    {
                        CurrentTier = 2;
                        return true;
                    }
                }

                if (ClimbLadderUp(port, detector, ladder, curX, curY, isCancelled))
                {
                    CurrentTier = 2;
                    return true;
                }
            }

            // Dự phòng nếu chưa đo chuẩn tọa độ dây hoặc map chỉ cần nhảy thẳng lên (JUMP_UP)
            OnLog?.Invoke("🪜 Dự phòng: Thử JUMP_UP + UP để nhảy/bám lên Tầng 2...");
            for (int t = 0; t < 2; t++)
            {
                if (isCancelled()) return false;
                port.WriteLine("JUMP_UP");
                Thread.Sleep(110);
                for (int u = 0; u < 14; u++)
                {
                    if (isCancelled()) return false;
                    port.WriteLine("UP");
                    Thread.Sleep(65);
                }

                if (detector != null && detector.GetPlayerMinimapPercentage(out float _, out float ny2, out _) && ny2 <= t2TargetY + 6.0f)
                {
                    CurrentTier = 2;
                    OnLog?.Invoke($"✅ Đã lên lại Tầng 2 thành công (Y={ny2:F1}%)!");
                    return true;
                }
            }

            CurrentTier = 2;
            return false;
        }

        /// <summary>
        /// Logic đổi tầng tuần hoàn ĐA TẦNG (2, 3, 4+ tầng):
        /// - Leo lần lượt T1 -> T2 -> T3 -> ... -> MaxTier bằng dây/thang.
        /// - Khi lên tới đỉnh MaxTier: Đảo chiều đi xuống (Nhảy tụt JUMP_DOWN hoặc Trèo dây xuống bằng DOWN_DOWN).
        /// - Nếu JUMP_DOWN không rơi được (sàn đặc) -> Tự động tìm dây gần nhất để trèo xuống!
        /// </summary>
        public bool ExecuteVerticalCycleTransition(
            SerialPort port,
            MapProfile profile,
            float currentXPct,
            float currentYPct,
            MonsterDetector? detector = null,
            Func<bool>? isCancelled = null)
        {
            isCancelled ??= () => false;

            var currentPlat = profile.GetPlatformBelow(currentXPct, currentYPct);
            int curTier = currentPlat?.Tier ?? CurrentTier;
            int minTier = profile.GetMinTier();
            int maxTier = profile.GetMaxTier();

            // Tự đảo chiều nếu đã chạm đáy hoặc chạm đỉnh
            if (curTier <= minTier) CycleDirection = 1;
            else if (curTier >= maxTier) CycleDirection = -1;

            // =========================================================================
            // HƯỚNG ĐI LÊN (CycleDirection > 0): TÌM THANG/DÂY LEO LÊN TẦNG KẾ TIẾP
            // =========================================================================
            if (CycleDirection > 0)
            {
                var ladderUp = profile.FindLadderToClimbUp(currentXPct, curTier);
                if (ladderUp != null)
                {
                    bool ok = ClimbLadderUp(port, detector, ladderUp, currentXPct, currentYPct, isCancelled);
                    if (ok) return true;
                }

                // Nếu tầng này không có dây leo lên -> đổi chiều đi xuống
                if (curTier > minTier)
                {
                    CycleDirection = -1;
                }
                else
                {
                    return false;
                }
            }

            // =========================================================================
            // HƯỚNG ĐI XUỐNG (CycleDirection < 0): TRÈO DÂY XUỐNG HOẶC NHẢY TỤT BỤC
            // =========================================================================
            var ladderDown = profile.FindLadderToClimbDown(currentXPct, curTier);
            bool preferClimbDown =
                (currentPlat != null && string.Equals(currentPlat.DropDir, "CLIMB_DOWN", StringComparison.OrdinalIgnoreCase)) ||
                (ladderDown != null && ladderDown.PreferClimbDown);

            // Phương án A: Ưu tiên trèo dây đi xuống (dùng cho sàn không nhảy xuyên được hoặc người dùng chọn trèo dây)
            if (preferClimbDown && ladderDown != null)
            {
                if (ClimbLadderDown(port, detector, ladderDown, currentXPct, currentYPct, isCancelled))
                {
                    return true;
                }
            }

            // Phương án B: Nhảy tụt bục nhanh (JUMP_DOWN) tại điểm DropX
            if (currentPlat?.DropX != null)
            {
                float dropX = currentPlat.DropX.Value;
                if (Math.Abs(dropX - currentXPct) > 3.5f)
                {
                    OnLog?.Invoke($"🪂 Di chuyển tới điểm nhảy xuống DropX={dropX:F1}%...");
                    AlignToX(port, detector, dropX, ref currentXPct, ref currentYPct, isCancelled, tolerancePct: 3.5f, maxAttempts: 8);
                }
            }

            float beforeDropY = currentYPct;
            OnLog?.Invoke($"🪂 Nhảy tụt xuống tầng dưới (JUMP_DOWN) từ Tầng {curTier}...");
            port.WriteLine("JUMP_DOWN");
            Thread.Sleep(rand.Next(720, 900));

            // Kiểm tra xem nhân vật có thật sự rơi xuống tầng dưới không
            if (detector != null && detector.GetPlayerMinimapPercentage(out float afterX, out float afterY, out _))
            {
                if (afterY - beforeDropY >= 5.0f)
                {
                    var newPlat = profile.GetPlatformBelow(afterX, afterY);
                    CurrentTier = newPlat?.Tier ?? Math.Max(minTier, curTier - 1);
                    tierStartTime = DateTime.Now;
                    OnLog?.Invoke($"✅ Đã nhảy xuống Tầng {CurrentTier} an toàn (Y={afterY:F1}%)!");
                    return true;
                }

                // Nếu sàn không cho nhảy xuyên -> Tự động chuyển sang phương án TRÈO DÂY XUỐNG!
                if (ladderDown != null)
                {
                    OnLog?.Invoke("⚠️ Bục không nhảy xuyên được -> Tự động chuyển sang TRÈO DÂY XUỐNG!");
                    return ClimbLadderDown(port, detector, ladderDown, afterX, afterY, isCancelled);
                }
            }

            CurrentTier = Math.Max(minTier, curTier - 1);
            tierStartTime = DateTime.Now;
            return true;
        }
    }
}
