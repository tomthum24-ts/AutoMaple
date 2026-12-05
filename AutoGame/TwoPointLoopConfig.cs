using Newtonsoft.Json;

namespace AutoGame
{
    public class TwoPointLoopConfig
    {
        public float UpPointX { get; set; } = 25.0f;       // Tọa độ X% điểm JUMP_UP (ở Tầng dưới)
        public float UpPointY { get; set; } = 84.0f;       // Tọa độ Y% Tầng dưới lúc đứng ở điểm JUMP_UP
        public float DownPointX { get; set; } = 80.0f;     // Tọa độ X% điểm JUMP_DOWN (ở Tầng trên)
        public float DownPointY { get; set; } = 55.0f;     // Tọa độ Y% Tầng trên lúc đứng ở điểm JUMP_DOWN
        public int Tier2Rounds { get; set; } = 1;          // 1 = vòng tròn liên tục; 2 = quét T2 đi-về 1 vòng thêm rồi mới xuống
        public int AttackMinHits { get; set; } = 3;        // Số lần đánh tối thiểu sau mỗi lần JUMP_LEFT / JUMP_RIGHT
        public int AttackMaxHits { get; set; } = 5;        // Số lần đánh tối đa sau mỗi lần JUMP_LEFT / JUMP_RIGHT
        public bool HasUpPoint { get; set; } = false;
        public bool HasDownPoint { get; set; } = false;

        private static string ConfigPath => Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "two_point_loop.json");

        public static TwoPointLoopConfig Load()
        {
            try
            {
                if (File.Exists(ConfigPath))
                {
                    var loaded = JsonConvert.DeserializeObject<TwoPointLoopConfig>(File.ReadAllText(ConfigPath));
                    if (loaded != null) return loaded;
                }
            }
            catch { }
            return new TwoPointLoopConfig();
        }

        public void Save()
        {
            try
            {
                File.WriteAllText(ConfigPath, JsonConvert.SerializeObject(this, Formatting.Indented));
            }
            catch { }
        }
    }
}
