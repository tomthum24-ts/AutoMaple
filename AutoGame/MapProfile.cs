using Newtonsoft.Json;

namespace AutoGame
{
    public class MinimapRoiConfig
    {
        public int X { get; set; } = 8;
        public int Y { get; set; } = 65;
        public int W { get; set; } = 210;
        public int H { get; set; } = 150;
        public bool Enabled { get; set; } = false;
    }

    public class PlatformInfo
    {
        public string Id { get; set; } = "T1";
        public string Name { get; set; } = "Tầng 1";
        public float X1 { get; set; } = 5f;       // % Minimap bên trái
        public float X2 { get; set; } = 95f;      // % Minimap bên phải
        public float Y { get; set; } = 80f;       // % Minimap độ cao mặt bục
        public float? YLeft { get; set; }         // Hỗ trợ bục dốc (độ cao bên trái)
        public float? YRight { get; set; }        // Hỗ trợ bục dốc (độ cao bên phải)
        public int Tier { get; set; } = 1;        // Tầng (1: Đáy, 2: Tầng 2, 3: Tầng 3...)
        public bool Narrow { get; set; } = false; // Bục hẹp/đảo nhỏ
        public float? DropX { get; set; }         // Điểm an toàn để nhảy rơi xuống tầng dưới (% X)
        public string DropDir { get; set; } = "DOWN"; // "DOWN" (nhảy tụt bục), "CLIMB_DOWN" (trèo dây xuống), "LEFT", "RIGHT"

        public float GetYAtX(float x)
        {
            if (YLeft.HasValue && YRight.HasValue && X2 > X1)
            {
                float ratio = Math.Clamp((x - X1) / (X2 - X1), 0f, 1f);
                return YLeft.Value + ratio * (YRight.Value - YLeft.Value);
            }
            return Y;
        }
    }

    public class LadderOrRopeInfo
    {
        public string Name { get; set; } = "Thang/Dây";
        public float X { get; set; } = 50f;              // % Minimap vị trí dây/thang
        public float YTop { get; set; } = 25f;           // % Minimap đỉnh dây
        public float YBot { get; set; } = 75f;           // % Minimap chân dây
        public int FromTier { get; set; } = 1;           // Từ tầng dưới
        public int ToTier { get; set; } = 2;             // Lên tầng trên
        public string ExitSide { get; set; } = "NONE";   // Hướng bung khỏi thang/dây khi lên đỉnh ("NONE", "LEFT", "RIGHT")
        public float UpSeconds { get; set; } = 2.8f;     // Thời gian leo tối đa (timeout dự phòng)
        public bool CanClimbDown { get; set; } = true;   // Có thể bám dây trèo xuống không
        public bool PreferClimbDown { get; set; } = false; // Ưu tiên trèo dây xuống thay vì nhảy tụt JUMP_DOWN
    }

    public class MapProfile
    {
        public string Name { get; set; } = "Map Mặc Định";
        public string FarmMode { get; set; } = "VERTICAL_CYCLE"; // "VERTICAL_CYCLE" (Trên <-> Dưới) hoặc "CURRENT_PLAT"
        public float EdgeMargin { get; set; } = 3.0f; // % cách mép để không vô tình rơi bục
        public MinimapRoiConfig? MinimapRoi { get; set; }

        public List<PlatformInfo> Platforms { get; set; } = new();
        public List<LadderOrRopeInfo> LaddersAndRopes { get; set; } = new();

        public int GetMaxTier() => Platforms.Count > 0 ? Platforms.Max(p => p.Tier) : 1;
        public int GetMinTier() => Platforms.Count > 0 ? Platforms.Min(p => p.Tier) : 1;

        /// <summary>
        /// Tìm bục đứng ngay dưới chân nhân vật dựa vào tọa độ % trên minimap
        /// </summary>
        public PlatformInfo? GetPlatformBelow(float xPct, float yPct)
        {
            PlatformInfo? best = null;
            float bestDist = float.MaxValue;

            foreach (var p in Platforms)
            {
                if (xPct >= p.X1 - 5f && xPct <= p.X2 + 5f)
                {
                    float py = p.GetYAtX(xPct);
                    float dy = py - yPct;
                    // Nhân vật đang đứng trên bục hoặc chân chạm mặt bục (dy trong khoảng -8% đến +16%)
                    if (dy >= -8f && dy <= 16f && Math.Abs(dy) < bestDist)
                    {
                        best = p;
                        bestDist = Math.Abs(dy);
                    }
                }
            }

            // Nếu không khớp X hoàn toàn, tìm tầng gần nhất theo Y
            if (best == null && Platforms.Count > 0)
            {
                foreach (var p in Platforms)
                {
                    float dy = Math.Abs(p.GetYAtX(xPct) - yPct);
                    if (dy <= 14f && dy < bestDist)
                    {
                        best = p;
                        bestDist = dy;
                    }
                }
            }

            return best;
        }

        /// <summary>
        /// Tính biên trái/phải an toàn để nhân vật tuần tra trên bục không bị trượt chân rơi xuống
        /// </summary>
        public (float MinX, float MaxX, PlatformInfo? CurrentPlat) GetSafeBounds(float xPct, float yPct, float defaultMin = 8f, float defaultMax = 92f)
        {
            var plat = GetPlatformBelow(xPct, yPct);
            if (plat != null)
            {
                float minX = Math.Max(defaultMin, plat.X1 + EdgeMargin);
                float maxX = Math.Min(defaultMax, plat.X2 - EdgeMargin);
                if (maxX <= minX)
                {
                    minX = plat.X1;
                    maxX = plat.X2;
                }
                return (minX, maxX, plat);
            }
            return (defaultMin, defaultMax, null);
        }

        /// <summary>
        /// Tìm cầu thang hoặc dây leo gần nhất để leo LÊN từ curTier lên tầng cao hơn
        /// </summary>
        public LadderOrRopeInfo? FindLadderToClimbUp(float currentXPct, int curTier)
        {
            LadderOrRopeInfo? best = null;
            float minDistance = float.MaxValue;

            foreach (var r in LaddersAndRopes)
            {
                if (r.FromTier == curTier && r.ToTier > curTier)
                {
                    float dist = Math.Abs(r.X - currentXPct);
                    if (dist < minDistance)
                    {
                        minDistance = dist;
                        best = r;
                    }
                }
            }

            return best;
        }

        /// <summary>
        /// Tìm cầu thang hoặc dây leo gần nhất để trèo XUỐNG từ curTier xuống tầng thấp hơn
        /// </summary>
        public LadderOrRopeInfo? FindLadderToClimbDown(float currentXPct, int curTier)
        {
            LadderOrRopeInfo? best = null;
            float minDistance = float.MaxValue;

            foreach (var r in LaddersAndRopes)
            {
                if (r.CanClimbDown && ((r.ToTier == curTier && r.FromTier < curTier) || (r.FromTier == curTier && r.ToTier < curTier)))
                {
                    float dist = Math.Abs(r.X - currentXPct);
                    if (dist < minDistance)
                    {
                        minDistance = dist;
                        best = r;
                    }
                }
            }

            return best;
        }

        /// <summary>
        /// Tìm cầu thang hoặc dây leo gần nhất để di chuyển giữa 2 tầng cụ thể
        /// </summary>
        public LadderOrRopeInfo? FindClosestLadder(float currentXPct, int fromTier, int toTier)
        {
            LadderOrRopeInfo? best = null;
            float minDistance = float.MaxValue;

            foreach (var r in LaddersAndRopes)
            {
                if ((r.FromTier == fromTier && r.ToTier == toTier) ||
                    (r.FromTier == toTier && r.ToTier == fromTier))
                {
                    float dist = Math.Abs(r.X - currentXPct);
                    if (dist < minDistance)
                    {
                        minDistance = dist;
                        best = r;
                    }
                }
            }

            return best;
        }
    }

    public static class MapProfilePresets
    {
        /// <summary>
        /// Profile chuẩn cho Map Hải Tặc (빨간코 해적단 소굴 - Hang Ổ Hải Tặc Mũi Đỏ 2/3)
        /// Cấu trúc 3 tầng điển hình của map Hải Tặc với dây thừng/thang tàu nối các tầng,
        /// hỗ trợ cả TRÈO LÊN và TRÈO XUỐNG / NHẢY TỤT.
        /// (Có thể dùng nút '📍 Ghi Tọa Độ' trên Form để cân chỉnh lại X/Y chuẩn 100% theo màn hình thực tế!)
        /// </summary>
        public static MapProfile HaiTac => new()
        {
            Name = "Map Hải Tặc (빨간코 해적단 소굴 - 3 Tầng)",
            FarmMode = "VERTICAL_CYCLE",
            EdgeMargin = 2.5f,
            Platforms = new List<PlatformInfo>
            {
                new PlatformInfo
                {
                    Id = "T3_TOP",
                    Name = "Tầng 3 (Boong Trên Hải Tặc)",
                    X1 = 12.0f,
                    X2 = 88.0f,
                    Y = 26.0f,
                    Tier = 3,
                    Narrow = false,
                    DropX = 50.0f,
                    DropDir = "DOWN"
                },
                new PlatformInfo
                {
                    Id = "T2_MID",
                    Name = "Tầng 2 (Sàn Giữa Hải Tặc)",
                    X1 = 10.0f,
                    X2 = 90.0f,
                    Y = 55.0f,
                    Tier = 2,
                    Narrow = false,
                    DropX = 50.0f,
                    DropDir = "DOWN"
                },
                new PlatformInfo
                {
                    Id = "T1_BOT",
                    Name = "Tầng 1 (Đáy Tàu Hải Tặc)",
                    X1 = 6.0f,
                    X2 = 94.0f,
                    Y = 84.0f,
                    Tier = 1,
                    Narrow = false
                }
            },
            LaddersAndRopes = new List<LadderOrRopeInfo>
            {
                new LadderOrRopeInfo
                {
                    Name = "Thang/Dây Trái T1 <-> T2",
                    X = 24.0f,
                    YTop = 55.0f,
                    YBot = 84.0f,
                    FromTier = 1,
                    ToTier = 2,
                    ExitSide = "NONE",
                    UpSeconds = 2.6f,
                    CanClimbDown = true,
                    PreferClimbDown = false
                },
                new LadderOrRopeInfo
                {
                    Name = "Thang/Dây Phải T1 <-> T2",
                    X = 76.0f,
                    YTop = 55.0f,
                    YBot = 84.0f,
                    FromTier = 1,
                    ToTier = 2,
                    ExitSide = "NONE",
                    UpSeconds = 2.6f,
                    CanClimbDown = true,
                    PreferClimbDown = false
                },
                new LadderOrRopeInfo
                {
                    Name = "Thang/Dây Giữa T2 <-> T3",
                    X = 50.0f,
                    YTop = 26.0f,
                    YBot = 55.0f,
                    FromTier = 2,
                    ToTier = 3,
                    ExitSide = "NONE",
                    UpSeconds = 2.6f,
                    CanClimbDown = true,
                    PreferClimbDown = false
                }
            }
        };

        /// <summary>
        /// Profile chuẩn cho bản đồ 버섯의 성 - 마천루 6 (Lâu đài Nấm 6)
        /// </summary>
        public static MapProfile MushroomCastle6 => new()
        {
            Name = "버섯의 성 - 마천루 6 (Lâu Đài Nấm 6)",
            FarmMode = "VERTICAL_CYCLE",
            EdgeMargin = 2.5f,
            Platforms = new List<PlatformInfo>
            {
                new PlatformInfo
                {
                    Id = "T2_TOP",
                    Name = "Tầng 2 (Bục Thành Trên)",
                    X1 = 28.0f,
                    X2 = 94.0f,
                    Y = 24.5f,
                    Tier = 2,
                    Narrow = false,
                    DropX = 35.0f,
                    DropDir = "DOWN"
                },
                new PlatformInfo
                {
                    Id = "T1_BOT",
                    Name = "Tầng 1 (Đáy Thành Dưới)",
                    X1 = 6.0f,
                    X2 = 95.0f,
                    Y = 84.0f,
                    Tier = 1,
                    Narrow = false
                }
            },
            LaddersAndRopes = new List<LadderOrRopeInfo>
            {
                new LadderOrRopeInfo
                {
                    Name = "Thang Gỗ/Sắt Leo Lên Tầng 2 (x=34.5%)",
                    X = 34.5f,
                    YTop = 24.5f,
                    YBot = 84.0f,
                    FromTier = 1,
                    ToTier = 2,
                    ExitSide = "RIGHT",
                    UpSeconds = 2.8f,
                    CanClimbDown = true,
                    PreferClimbDown = false
                }
            }
        };

        /// <summary>
        /// Profile chuẩn Hầm Mỏ 3 (폐광3) từ source maple_planet_auto
        /// </summary>
        public static MapProfile HamMo3 => new()
        {
            Name = "폐광3 (Hầm Mỏ 3 - Chuẩn 4 Tầng)",
            FarmMode = "VERTICAL_CYCLE",
            EdgeMargin = 2.2f,
            Platforms = new List<PlatformInfo>
            {
                new PlatformInfo { Id = "T4_L", Name = "T4 Đỉnh Trái", X1 = 4.5f, X2 = 39.5f, Y = 17.5f, Tier = 4, DropX = 40.5f, DropDir = "RIGHT" },
                new PlatformInfo { Id = "T4_R", Name = "T4 Đỉnh Phải", X1 = 57.5f, X2 = 97.5f, Y = 24.0f, Tier = 4, DropX = 56.8f, DropDir = "LEFT" },
                new PlatformInfo { Id = "T3_M", Name = "T3 Dốc Giữa", X1 = 10.5f, X2 = 64.8f, Y = 35.5f, YLeft = 30.0f, YRight = 42.4f, Tier = 3, DropX = 64.9f, DropDir = "RIGHT" },
                new PlatformInfo { Id = "T2_L", Name = "T2 Dưới Trái", X1 = 4.5f, X2 = 32.5f, Y = 61.5f, Tier = 2, DropX = 16.7f, DropDir = "RIGHT" },
                new PlatformInfo { Id = "T2_R", Name = "T2 Dưới Phải", X1 = 50.0f, X2 = 97.5f, Y = 61.5f, Tier = 2, DropX = 34.0f, DropDir = "LEFT" },
                new PlatformInfo { Id = "T1_B", Name = "T1 Đáy Hầm Mỏ", X1 = 5.0f, X2 = 80.5f, Y = 87.5f, Tier = 1, DropX = 49.5f, DropDir = "RIGHT" }
            },
            LaddersAndRopes = new List<LadderOrRopeInfo>
            {
                new LadderOrRopeInfo { Name = "Dây T1->T2 Phải", X = 49.5f, YTop = 61.5f, YBot = 87.5f, FromTier = 1, ToTier = 2, ExitSide = "RIGHT", UpSeconds = 3.5f },
                new LadderOrRopeInfo { Name = "Dây T2->T3 Giữa", X = 67.7f, YTop = 38.8f, YBot = 61.5f, FromTier = 2, ToTier = 3, ExitSide = "LEFT", UpSeconds = 2.5f },
                new LadderOrRopeInfo { Name = "Dây T2->T3 Trái", X = 16.7f, YTop = 38.1f, YBot = 61.5f, FromTier = 2, ToTier = 3, ExitSide = "RIGHT", UpSeconds = 3.5f },
                new LadderOrRopeInfo { Name = "Dây T3->T4 Trái", X = 31.6f, YTop = 11.2f, YBot = 41.5f, FromTier = 3, ToTier = 4, ExitSide = "LEFT", UpSeconds = 3.0f },
                new LadderOrRopeInfo { Name = "Dây T3->T4 Phải", X = 58.1f, YTop = 21.1f, YBot = 52.0f, FromTier = 3, ToTier = 4, ExitSide = "RIGHT", UpSeconds = 2.5f }
            }
        };

        /// <summary>
        /// Profile chuẩn Rừng Cây Chết 4 (죽은나무의숲4)
        /// </summary>
        public static MapProfile RungCayChet4 => new()
        {
            Name = "죽은나무의숲4 (Rừng Cây Chết 4)",
            FarmMode = "VERTICAL_CYCLE",
            EdgeMargin = 2.5f,
            Platforms = new List<PlatformInfo>
            {
                new PlatformInfo { Id = "T4_L", Name = "Bục Cao Trái T4", X1 = 27.0f, X2 = 40.0f, Y = 17.5f, Tier = 4, Narrow = true },
                new PlatformInfo { Id = "T3_R", Name = "Bục Phải Dài T3", X1 = 56.2f, X2 = 88.5f, Y = 38.6f, Tier = 3, Narrow = false },
                new PlatformInfo { Id = "T2_C", Name = "Đảo Giữa T2", X1 = 43.0f, X2 = 50.8f, Y = 51.2f, Tier = 2, Narrow = true },
                new PlatformInfo { Id = "T1_L", Name = "Tầng Đáy T1", X1 = 5.5f, X2 = 95.0f, Y = 70.0f, Tier = 1, Narrow = false }
            },
            LaddersAndRopes = new List<LadderOrRopeInfo>
            {
                new LadderOrRopeInfo { Name = "Dây Bục Phải Trái", X = 57.8f, YTop = 38.6f, YBot = 71.5f, FromTier = 1, ToTier = 3, ExitSide = "RIGHT", UpSeconds = 3.2f },
                new LadderOrRopeInfo { Name = "Dây Bục Phải Giữa", X = 75.5f, YTop = 38.6f, YBot = 71.5f, FromTier = 1, ToTier = 3, ExitSide = "RIGHT", UpSeconds = 3.2f }
            }
        };

        public static Dictionary<string, MapProfile> GetBuiltInPresets() => new()
        {
            ["HaiTac"] = HaiTac,
            ["MushroomCastle6"] = MushroomCastle6,
            ["HamMo3"] = HamMo3,
            ["RungCayChet4"] = RungCayChet4
        };
    }

    public static class MapProfileManager
    {
        public static string GetProfilesDirectory()
        {
            string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "MapProfiles");
            if (!Directory.Exists(dir))
            {
                Directory.CreateDirectory(dir);
            }
            return dir;
        }

        /// <summary>
        /// Đảm bảo các Preset mẫu (bao gồm Map Hải Tặc) luôn sẵn có trong thư mục MapProfiles
        /// </summary>
        public static void EnsureDefaultProfilesExist()
        {
            string dir = GetProfilesDirectory();
            foreach (var kv in MapProfilePresets.GetBuiltInPresets())
            {
                string file = Path.Combine(dir, $"{kv.Key}.json");
                if (!File.Exists(file))
                {
                    SaveProfile(kv.Key, kv.Value);
                }
            }
        }

        public static List<string> ListProfileNames()
        {
            EnsureDefaultProfilesExist();
            string dir = GetProfilesDirectory();
            return Directory.GetFiles(dir, "*.json")
                .Select(f => Path.GetFileNameWithoutExtension(f))
                .OrderBy(n => n == "HaiTac" ? 0 : 1)
                .ThenBy(n => n)
                .ToList();
        }

        public static void SaveProfile(string profileKey, MapProfile profile)
        {
            string safeName = profileKey.Trim();
            foreach (char c in Path.GetInvalidFileNameChars())
            {
                safeName = safeName.Replace(c, '_');
            }
            if (string.IsNullOrEmpty(safeName)) safeName = "CustomMap";

            string path = Path.Combine(GetProfilesDirectory(), $"{safeName}.json");
            string json = JsonConvert.SerializeObject(profile, Formatting.Indented);
            File.WriteAllText(path, json);
        }

        public static MapProfile LoadProfile(string profileKey)
        {
            string path = Path.Combine(GetProfilesDirectory(), $"{profileKey}.json");
            if (File.Exists(path))
            {
                try
                {
                    string json = File.ReadAllText(path);
                    var loaded = JsonConvert.DeserializeObject<MapProfile>(json);
                    if (loaded != null) return loaded;
                }
                catch { }
            }

            var presets = MapProfilePresets.GetBuiltInPresets();
            if (presets.TryGetValue(profileKey, out var preset)) return preset;
            return MapProfilePresets.HaiTac;
        }
    }
}
