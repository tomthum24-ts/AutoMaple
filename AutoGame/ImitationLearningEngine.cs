using Newtonsoft.Json;
using System.IO.Ports;

namespace AutoGame
{
    public class BehaviorSample
    {
        public float X { get; set; }              // Tọa độ Minimap X% (0..100)
        public float Y { get; set; }              // Tọa độ Minimap Y% (0..100)
        public bool HasMob { get; set; }          // Có thấy quái trên màn hình không
        public float MobDx { get; set; }          // Khoảng cách ngang tới quái (px)
        public float MobDy { get; set; }          // Khoảng cách dọc tới quái (px)
        public int Facing { get; set; } = 1;      // -1: Trái, +1: Phải
        public string Action { get; set; } = "";  // WALK_LEFT, WALK_RIGHT, JUMP_LEFT, JUMP_RIGHT, JUMP_UP, JUMP_DOWN, CLIMB_UP, CLIMB_DOWN, ATTACK_LEFT, ATTACK_RIGHT, BUFF:<KEY>
        public int HoldMs { get; set; } = 180;    // Thời lượng giữ phím ước lượng (ms)
    }

    public class PlaystyleModel
    {
        public string Name { get; set; } = "LoiChoi_MacDinh";
        public string AttackKey { get; set; } = "w";
        public DateTime UpdatedAt { get; set; } = DateTime.Now;
        public List<BehaviorSample> Samples { get; set; } = new();
    }

    public static class PlaystyleManager
    {
        public static string GetPlaystylesDirectory()
        {
            string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Playstyles");
            if (!Directory.Exists(dir))
            {
                Directory.CreateDirectory(dir);
            }
            return dir;
        }

        public static List<string> ListPlaystyleNames()
        {
            string dir = GetPlaystylesDirectory();
            return Directory.GetFiles(dir, "*.json")
                .OrderByDescending(f => File.GetLastWriteTime(f))
                .Select(f => Path.GetFileNameWithoutExtension(f))
                .ToList();
        }

        public static void Save(string name, PlaystyleModel model)
        {
            string safe = name.Trim();
            foreach (char c in Path.GetInvalidFileNameChars())
            {
                safe = safe.Replace(c, '_');
            }
            if (string.IsNullOrEmpty(safe)) safe = "LoiChoi_MacDinh";

            model.Name = safe;
            model.UpdatedAt = DateTime.Now;
            string path = Path.Combine(GetPlaystylesDirectory(), $"{safe}.json");
            File.WriteAllText(path, JsonConvert.SerializeObject(model, Formatting.Indented));
        }

        public static PlaystyleModel? Load(string name)
        {
            string path = Path.Combine(GetPlaystylesDirectory(), $"{name}.json");
            if (!File.Exists(path)) return null;
            try
            {
                return JsonConvert.DeserializeObject<PlaystyleModel>(File.ReadAllText(path));
            }
            catch
            {
                return null;
            }
        }

        public static void Delete(string name)
        {
            string path = Path.Combine(GetPlaystylesDirectory(), $"{name}.json");
            if (File.Exists(path))
            {
                File.Delete(path);
            }
        }
    }

    /// <summary>
    /// Bộ não AI Học Bắt Chước Theo Quỹ Đạo + Phản Xạ (Trajectory-Guided Imitation Learning):
    /// - Mô phỏng nối tiếp đúng chuỗi di chuyển, nhảy, leo dây & đánh quái bạn đã chơi mẫu.
    /// - Không bao giờ bị kẹt đứng yên spam chiêu W (tối đa 2 nhịp đánh liên tiếp là tự chuyển sang bước di chuyển kế tiếp).
    /// - Tự đồng bộ lại điểm trên quỹ đạo nếu bị quái húc lệch tầng + chống kẹt tuyệt đối.
    /// </summary>
    public class ImitationLearningEngine
    {
        private readonly Random rand = new();
        private int seqIndex = 0;
        private int consecutiveAttacks = 0;
        private float lastRefX = -1f;
        private float lastRefY = -1f;
        private DateTime lastMovedTime = DateTime.Now;
        private int currentFacing = 1; // -1: Trái, +1: Phải
        private int stuckRecoverDir = 1;

        public int CurrentStepIndex => seqIndex;
        public event Action<string>? OnLog;

        public void ResetRuntimeState()
        {
            seqIndex = 0;
            consecutiveAttacks = 0;
            lastRefX = -1f;
            lastRefY = -1f;
            lastMovedTime = DateTime.Now;
            currentFacing = 1;
        }

        private static bool IsAttackAction(string action)
        {
            return action == "ATTACK_LEFT" || action == "ATTACK_RIGHT";
        }

        /// <summary>
        /// Chọn hành động kế tiếp theo quỹ đạo đã học kết hợp vị trí Minimap & quái thực tế
        /// </summary>
        public (string Action, int HoldMs, float Confidence, bool IsRecovery) PredictAction(
            PlaystyleModel model,
            float curX,
            float curY,
            bool hasMob,
            float mobDx,
            float mobDy,
            int kNeighbors = 7)
        {
            int total = model.Samples.Count;
            if (total == 0)
            {
                return ("JUMP_RIGHT", 220, 0f, true);
            }

            if (seqIndex < 0 || seqIndex >= total)
            {
                seqIndex = 0;
            }

            // 1. Chống kẹt tuyệt đối: nếu tọa độ không đổi > 4.0s -> ép nhảy đổi hướng gỡ kẹt!
            if (lastRefX < 0 || Math.Abs(curX - lastRefX) >= 2.0f || Math.Abs(curY - lastRefY) >= 2.0f)
            {
                lastRefX = curX;
                lastRefY = curY;
                lastMovedTime = DateTime.Now;
            }
            else if ((DateTime.Now - lastMovedTime).TotalSeconds >= 4.0)
            {
                lastMovedTime = DateTime.Now;
                consecutiveAttacks = 0;
                stuckRecoverDir = -stuckRecoverDir;
                string recoverAct = stuckRecoverDir > 0 ? "JUMP_RIGHT" : "JUMP_LEFT";
                // Nhảy con trỏ tới bước di chuyển tiếp theo trong mẫu
                AdvanceToNextMove(model);
                OnLog?.Invoke($"🔄 [AI Gỡ kẹt] Đứng 1 chỗ >4s -> Thực hiện {recoverAct} và tiếp tục bước {seqIndex + 1}/{total}");
                return (recoverAct, 220, 0.7f, true);
            }

            // 2. Nếu vừa đánh liên tiếp >= 2 nhịp -> BẮT BUỘC lướt qua các mẫu ATTACK trùng lặp để lấy bước DI CHUYỂN/NHẢY/LEO kế tiếp!
            if (consecutiveAttacks >= 2 && IsAttackAction(model.Samples[seqIndex].Action))
            {
                AdvanceToNextMove(model);
            }

            // 3. Nếu phát hiện nhân vật đang ở khác tầng quá xa so với bước quỹ đạo hiện tại -> Tự đồng bộ lại điểm gần nhất trên quỹ đạo!
            var curSample = model.Samples[seqIndex];
            if (Math.Abs(curY - curSample.Y) >= 22.0f)
            {
                int bestIdx = FindBestMatchingIndex(model, curX, curY, preferMovement: consecutiveAttacks >= 1);
                if (bestIdx >= 0)
                {
                    seqIndex = bestIdx;
                    curSample = model.Samples[seqIndex];
                }
            }

            // 4. Lấy hành động từ quỹ đạo tại seqIndex (có trộn nhẹ với các điểm lân cận trong cửa sổ nhỏ 3 bước)
            string chosenAction = curSample.Action;
            int holdMs = curSample.HoldMs > 0 ? curSample.HoldMs : 200;
            float confidence = 0.90f;

            // Nếu AI chọn ĐÁNH và mắt AI đang thấy quái thật trên cùng tầng -> tự xoay đúng mặt về phía quái!
            if (IsAttackAction(chosenAction) && hasMob && Math.Abs(mobDy) <= 85)
            {
                chosenAction = mobDx >= 0 ? "ATTACK_RIGHT" : "ATTACK_LEFT";
            }

            // Cập nhật bộ đếm & đẩy con trỏ quỹ đạo sang bước tiếp theo (đảm bảo luôn tiến về phía trước!)
            if (IsAttackAction(chosenAction))
            {
                consecutiveAttacks++;
            }
            else
            {
                consecutiveAttacks = 0;
            }

            seqIndex = (seqIndex + 1) % total;

            return (chosenAction, holdMs, confidence, false);
        }

        private void AdvanceToNextMove(PlaystyleModel model)
        {
            int total = model.Samples.Count;
            if (total == 0) return;

            for (int step = 1; step <= total; step++)
            {
                int idx = (seqIndex + step) % total;
                if (!IsAttackAction(model.Samples[idx].Action))
                {
                    seqIndex = idx;
                    return;
                }
            }
            seqIndex = (seqIndex + 1) % total;
        }

        private static int FindBestMatchingIndex(PlaystyleModel model, float curX, float curY, bool preferMovement)
        {
            int bestIdx = -1;
            double bestDist = double.MaxValue;

            for (int i = 0; i < model.Samples.Count; i++)
            {
                var s = model.Samples[i];
                if (string.IsNullOrEmpty(s.Action)) continue;

                double d = Math.Abs(curY - s.Y) * 2.8 + Math.Abs(curX - s.X) * 1.4;
                if (preferMovement && IsAttackAction(s.Action))
                {
                    d += 12.0;
                }

                if (d < bestDist)
                {
                    bestDist = d;
                    bestIdx = i;
                }
            }

            return bestIdx;
        }

        /// <summary>
        /// Thực thi hành động tốc độ cao sát với tay người thật qua cổng Arduino.
        /// CHỈ dùng đúng các lệnh phần cứng Arduino hỗ trợ:
        /// JUMP_LEFT, JUMP_RIGHT, JUMP_UP, JUMP_DOWN, LEFT, RIGHT, UP, DOWN và phím đơn (w, s, a, d...).
        /// TUYỆT ĐỐI KHÔNG gửi _DOWN / _UP!
        /// </summary>
        public void ExecutePredictedAction(SerialPort port, string action, int holdMs, string attackKey, Func<bool> isCancelled)
        {
            if (isCancelled() || !port.IsOpen) return;

            string atk = string.IsNullOrWhiteSpace(attackKey) ? "w" : attackKey.Trim().ToLower();

            switch (action)
            {
                case "WALK_LEFT":
                    currentFacing = -1;
                    SendRepeatedKey(port, "LEFT", rand.Next(2, 4), 65, isCancelled);
                    break;

                case "WALK_RIGHT":
                    currentFacing = 1;
                    SendRepeatedKey(port, "RIGHT", rand.Next(2, 4), 65, isCancelled);
                    break;

                case "JUMP_LEFT":
                    currentFacing = -1;
                    port.WriteLine("JUMP_LEFT");
                    // Arduino đã tự delay 120ms bên trong jumpWithKey -> chờ thêm ~180-250ms để nối chuỗi nhảy siêu mượt!
                    Thread.Sleep(rand.Next(180, 250));
                    break;

                case "JUMP_RIGHT":
                    currentFacing = 1;
                    port.WriteLine("JUMP_RIGHT");
                    Thread.Sleep(rand.Next(180, 250));
                    break;

                case "JUMP_UP":
                    port.WriteLine("JUMP_UP");
                    Thread.Sleep(110);
                    SendRepeatedKey(port, "UP", 4, 65, isCancelled);
                    break;

                case "JUMP_DOWN":
                    port.WriteLine("JUMP_DOWN");
                    Thread.Sleep(rand.Next(280, 380));
                    break;

                case "CLIMB_UP":
                    SendRepeatedKey(port, "UP", 4, 65, isCancelled);
                    break;

                case "CLIMB_DOWN":
                    SendRepeatedKey(port, "DOWN", 4, 65, isCancelled);
                    break;

                case "ATTACK_LEFT":
                    if (currentFacing != -1)
                    {
                        port.WriteLine("LEFT");
                        Thread.Sleep(45);
                        currentFacing = -1;
                    }
                    SendAttackBurst(port, atk, rand.Next(2, 4), isCancelled);
                    break;

                case "ATTACK_RIGHT":
                    if (currentFacing != 1)
                    {
                        port.WriteLine("RIGHT");
                        Thread.Sleep(45);
                        currentFacing = 1;
                    }
                    SendAttackBurst(port, atk, rand.Next(2, 4), isCancelled);
                    break;

                default:
                    if (action.StartsWith("BUFF:"))
                    {
                        string key = action.Substring(5).Trim().ToLower();
                        if (!string.IsNullOrEmpty(key))
                        {
                            port.WriteLine(key);
                            Thread.Sleep(rand.Next(320, 480));
                        }
                    }
                    break;
            }
        }

        private void SendRepeatedKey(SerialPort port, string cmd, int times, int gapMs, Func<bool> isCancelled)
        {
            for (int i = 0; i < times; i++)
            {
                if (isCancelled()) break;
                port.WriteLine(cmd);
                Thread.Sleep(rand.Next(gapMs - 15, gapMs + 20));
            }
        }

        private void SendAttackBurst(SerialPort port, string key, int hits, Func<bool> isCancelled)
        {
            string kLower = key.ToLower();
            for (int i = 0; i < hits; i++)
            {
                if (isCancelled()) break;
                port.WriteLine(kLower);
                Thread.Sleep(rand.Next(135, 185));
            }
        }
    }
}
