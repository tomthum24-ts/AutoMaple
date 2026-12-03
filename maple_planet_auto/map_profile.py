"""Hồ sơ map: bục đứng, dốc nghiêng, dây cần cẩu, và nhận diện Quái/Nhân vật trên màn hình chính.

Hỗ trợ đầy đủ cả bản đồ hầm mỏ tối nhiều tầng (폐광3 - Hầm Mỏ Bỏ Hoang 3)
lẫn bản đồ tuyết sáng (죽은나무의숲4 - Rừng Cây Chết 4).
"""
import cv2
import numpy as np

EDGE_MARGIN = 2.2       # % chừa lại sát mép bục để không vô tình rơi khi đang tuần tra trên bục
PET_IGNORE_PX = 95        # px (720p): vùng quanh nhân vật bỏ qua vì là pet đi theo
FLOOR_TOLERANCE = 16.5  # % chiều cao tối đa từ chấm vàng xuống bục/dốc bên dưới

# 1. Hồ sơ chuẩn 100% đo trực tiếp từ 10 phút đánh tay thực tế của anh Bin trên Map 폐광3 (5703 mẫu Vision, 25 lần leo dây, 34 lần chuyển tầng)
PRESET_HAM_MO_3 = {
    "name": "폐광3 (Hầm Mỏ 3 - Chuẩn 10 Phút Anh Bin)",
    "minimap_roi": {"x": 5, "y": 79, "w": 132, "h": 107},
    "farm_mode": "VERTICAL_CYCLE",  # "VERTICAL_CYCLE" (Trên<->Xuống) | "CURRENT_PLAT" | "T3_SLOPE" | "BOTTOM_FLOOR"
    "good_ropes": [
        {"x": 49.5, "from_floor": 1, "to_floor": 2, "exit_side": "RIGHT", "dash_chain": 1, "exit_y": 61.5, "exit_raw_y": 61.5, "up_sec": 3.56, "name": "Dây T1->T2 Phải (x=49.5%)"},
        {"x": 80.1, "from_floor": 1, "to_floor": 1, "exit_side": "LEFT", "dash_chain": 1, "exit_y": 80.6, "exit_raw_y": 80.6, "up_sec": 1.90, "name": "Dây Hố Phải T1->T1 (x=80.1%)"},
        {"x": 67.7, "from_floor": 2, "to_floor": 3, "exit_side": "LEFT", "dash_chain": 1, "exit_y": 38.8, "exit_raw_y": 57.3, "up_sec": 2.45, "name": "Dây T2 Phải->T3 Giữa (x=67.7%)"},
        {"x": 16.7, "from_floor": 2, "to_floor": 3, "exit_side": "RIGHT", "dash_chain": 0, "no_exit_jump": True, "exit_y": 38.1, "exit_raw_y": 56.6, "up_sec": 3.55, "name": "Dây T2 Trái->T3 Trái (x=16.7%)"},
        {"x": 31.6, "from_floor": 3, "to_floor": 4, "exit_side": "LEFT", "dash_chain": 1, "exit_y": 11.2, "exit_raw_y": 29.7, "up_sec": 3.06, "name": "Dây T3->T4 Trái (x=31.6%)"},
        {"x": 58.1, "from_floor": 3, "to_floor": 4, "exit_side": "RIGHT", "dash_chain": 1, "exit_y": 21.1, "exit_raw_y": 39.6, "up_sec": 2.53, "name": "Dây T3->T4 Phải (x=58.1%)"},
    ],
    "color_rules": ["MINER_ZOMBIE", "FLY_EYE"],  # 폐광3: nhận Zombie Thợ Mỏ qua mũ cam + da xanh nhạt; quái khác dùng mẫu đã học
    "farm_zone": None,
    "platforms": [
        {
            "id": "T4_L",
            "name": "Tầng 4 Đỉnh Trái",
            "x1": 4.5,
            "x2": 39.5,
            "y": 17.5,
            "tier": 4,
            "narrow": False,
            "drop_x": 40.5,
            "drop_dir": "RIGHT",
        },
        {
            "id": "T4_R",
            "name": "Tầng 4 Đỉnh Phải",
            "x1": 57.5,
            "x2": 97.5,
            "y": 24.0,
            "tier": 4,
            "narrow": False,
            "drop_x": 56.8,
            "drop_dir": "LEFT",
        },
        {
            "id": "T3_M",
            "name": "Tầng 3 Dốc Giữa",
            "x1": 10.5,
            "x2": 64.8,
            "y": 35.5,
            "y_left": 30.0,
            "y_right": 42.4,
            "tier": 3,
            "narrow": False,
            "drop_x": 64.9,
            "drop_left_x": 11.3,
            "drop_dir": "RIGHT",
        },
        {
            "id": "T2_L",
            "name": "Tầng 2 Dưới Trái",
            "x1": 4.5,
            "x2": 32.5,
            "y": 61.5,
            "tier": 2,
            "narrow": False,
            "drop_x": 16.7,
            "drop_dir": "RIGHT",
        },
        {
            "id": "T2_R",
            "name": "Tầng 2 Dưới Phải",
            "x1": 50.0,
            "x2": 97.5,
            "y": 61.5,
            "y_left": 61.5,
            "y_right": 61.5,
            "tier": 2,
            "narrow": False,
            "drop_x": 34.0,
            "drop_dir": "LEFT",
        },
        {
            "id": "T1_B",
            "name": "Tầng 1 Đáy Hầm Mỏ",
            "x1": 5.0,
            "x2": 80.5,
            "y": 87.5,
            "y_left": 86.5,
            "y_right": 90.5,
            "tier": 1,
            "narrow": False,
            "drop_x": 49.5,
            "drop_dir": "RIGHT",
        },
    ],
    "ropes": [
        {"name": "Dây Cần Cẩu 1 (Lên T4 Trái x=31.6%)", "x": 31.6, "y_top": 11.2, "y_bot": 41.5, "from_tier": 3, "to_tier": 4},
        {"name": "Dây Cần Cẩu 2 (Lên T4 Phải x=58.1%)", "x": 58.1, "y_top": 21.1, "y_bot": 52.0, "from_tier": 3, "to_tier": 4},
        {"name": "Dây Cần Cẩu 3 (Lên T3 Giữa x=67.7%)", "x": 67.7, "y_top": 38.8, "y_bot": 61.5, "from_tier": 2, "to_tier": 3},
        {"name": "Dây Cần Cẩu 4 (Lên T3 Trái x=16.7%)", "x": 16.7, "y_top": 38.1, "y_bot": 61.5, "from_tier": 2, "to_tier": 3},
        {"name": "Dây Cần Cẩu 5 (Lên T2 Phải x=49.5%)", "x": 49.5, "y_top": 61.5, "y_bot": 87.5, "from_tier": 1, "to_tier": 2},
        {"name": "Dây Hố Phải T1 (x=80.1%)", "x": 80.1, "y_top": 80.6, "y_bot": 94.5, "from_tier": 1, "to_tier": 1},
    ],
    "obstacles": [],
}

# 2. Hồ sơ chuẩn 100% của Map 죽은나무의숲4 (Rừng Cây Chết 4)
PRESET_RUNG_CAY_CHET_4 = {
    "name": "죽은나무의숲4 (Rừng Cây Chết 4 - Chuẩn 100%)",
    "minimap_roi": {"x": 8, "y": 89, "w": 168, "h": 83},
    "color_rules": ["ZOMBIE"],
    "farm_mode": "VERTICAL_CYCLE",
    "farm_zone": None,
    "platforms": [
        {"id": "T4_L", "name": "Bục Cao Trái (T4)", "x1": 27.0, "x2": 40.0, "y": 17.5, "tier": 4, "narrow": True},
        {"id": "T3_S", "name": "Bục Bảng Gỗ (T3)", "x1": 22.0, "x2": 27.8, "y": 38.0, "tier": 3, "narrow": True},
        {"id": "T3_T", "name": "Bục Bia Mộ (T3)", "x1": 32.5, "x2": 42.0, "y": 38.6, "tier": 3, "narrow": True},
        {"id": "T3_R", "name": "Bục Phải Dài (Bãi Zombie T3)", "x1": 56.2, "x2": 88.5, "y": 38.6, "tier": 3, "narrow": False},
        {"id": "T2_C", "name": "Đảo Giữa Nhỏ (T2)", "x1": 43.0, "x2": 50.8, "y": 51.2, "tier": 2, "narrow": True},
        {"id": "T1_L", "name": "Tầng Đáy Trái-Giữa (T1)", "x1": 5.5, "x2": 52.0, "y": 67.5, "tier": 1, "narrow": False},
        {"id": "T1_R", "name": "Tầng Đáy Giữa-Phải (T1)", "x1": 50.0, "x2": 95.0, "y": 72.0, "tier": 1, "narrow": False},
    ],
    "ropes": [
        {"name": "Dây Bục Cao Trái", "x": 31.0, "y_top": 17.5, "y_bot": 38.0, "from_tier": 3, "to_tier": 4},
        {"name": "Dây Bia Mộ", "x": 38.2, "y_top": 38.6, "y_bot": 66.5, "from_tier": 1, "to_tier": 3},
        {"name": "Dây Đảo Giữa", "x": 46.8, "y_top": 51.2, "y_bot": 59.0, "from_tier": 1, "to_tier": 2},
        {"name": "Dây Bục Phải Trái", "x": 57.8, "y_top": 38.6, "y_bot": 71.5, "from_tier": 1, "to_tier": 3},
        {"name": "Dây Bục Phải Giữa", "x": 75.5, "y_top": 38.6, "y_bot": 71.5, "from_tier": 1, "to_tier": 3},
    ],
    "obstacles": [
        {"name": "Hố Rơi Giữa Tầng 3", "x1": 42.2, "x2": 55.8, "y1": 31.0, "y2": 43.0},
    ],
}


def new_profile(minimap_roi: dict, name: str = "Map Mặc Định") -> dict:
    return {
        "name": name,
        "minimap_roi": dict(minimap_roi),
        "farm_mode": "VERTICAL_CYCLE",
        "farm_zone": None,
        "obstacles": [],
        "platforms": [],
        "ropes": [],
    }


def _plat_y_at_x(plat: dict, x: float) -> float:
    """Tính cao độ Y của mặt bục tại vị trí X (hỗ trợ cả bục ngang lẫn bục dốc như Tầng 3 폐광3)."""
    if "y_left" in plat and "y_right" in plat and plat["x2"] > plat["x1"]:
        ratio = max(0.0, min(1.0, (x - plat["x1"]) / (plat["x2"] - plat["x1"])))
        return float(plat["y_left"]) + ratio * (float(plat["y_right"]) - float(plat["y_left"]))
    return float(plat["y"])


def platform_below(platforms: list, x: float, y: float):
    """Tìm bục đứng ngay bên dưới điểm (x, y) của nhân vật trên minimap (chuẩn xác theo 5703 mẫu thực tế của anh Bin)."""
    best = None
    best_dist = 999.0
    is_t2_zone = y >= 46.5 or (x < 35.0 and y >= 41.2) or (x > 64.8 and y >= 31.0)
    for p in platforms:
        tier = p.get("tier")
        if tier == 3 and is_t2_zone:
            continue
        if tier == 2 and not is_t2_zone:
            continue
        if p["x1"] - 3.5 <= x <= p["x2"] + 9.5:
            py = _plat_y_at_x(p, x)
            candidates_py = [py]
            if tier == 2 and py >= 55.0 and y < 52.0:
                candidates_py.append(py - 18.5)
            for py_c in candidates_py:
                dy = py_c - y
                if -6.5 <= dy <= FLOOR_TOLERANCE and abs(dy) < best_dist:
                    best = p
                    best_dist = abs(dy)
    return best


def get_safe_bounds(
    profile: dict,
    px: float,
    py: float,
    default_min: float = 6.0,
    default_max: float = 94.0,
) -> tuple[float, float, dict | None]:
    """
    Tính biên trái/phải an toàn (min_x, max_x, current_plat) theo % minimap dựa trên:
    1) Chế độ Bãi Cày (farm_mode) hoặc Vùng cày (farm_zone)
    2) Bục đang đứng dưới chân nhân vật
    3) Vật cản / Hố cấm (obstacles) cùng độ cao với nhân vật
    """
    lo, hi = float(default_min), float(default_max)
    plat = platform_below(profile.get("platforms", []), px, py)

    farm_mode = profile.get("farm_mode", "VERTICAL_CYCLE")
    if farm_mode == "T3_SLOPE":
        return 15.0, 63.0, plat
    elif farm_mode == "RIGHT_LONG_PLAT":
        return 58.2, 86.5, plat
    elif farm_mode == "BOTTOM_FLOOR":
        return 7.5, 92.5, plat

    if plat and (plat["x2"] - plat["x1"]) >= 5.0:
        lo = max(lo, plat["x1"] + EDGE_MARGIN)
        hi = min(hi, plat["x2"] - EDGE_MARGIN)

    fz = profile.get("farm_zone")
    if fz:
        lo = max(lo, float(fz["x1"]))
        hi = min(hi, float(fz["x2"]))

    for ob in profile.get("obstacles", []):
        if ob["y1"] - 4.0 <= py <= ob["y2"] + 4.0:
            if ob["x2"] <= px:
                lo = max(lo, float(ob["x2"]) + EDGE_MARGIN)
            elif ob["x1"] >= px:
                hi = min(hi, float(ob["x1"]) - EDGE_MARGIN)

    if lo >= hi:
        return float(default_min), float(default_max), plat
    return round(lo, 1), round(hi, 1), plat


def get_minimap_scroll_pct(crop_bgr: np.ndarray) -> float:
    """
    Đo độ cuộn dọc của minimap 폐광3 bằng vị trí 2 cổng dịch chuyển màu xanh cyan:
    - Ở Tầng 1 & Tầng 2: cổng xanh góc dưới phải hiện rõ hoặc cổng trên trái nằm cao (mean_y <= 22.5px) -> độ cuộn = 0.0%.
    - Khi lên đỉnh dây T2->T3, Tầng 3 và Tầng 4: minimap cuộn lên làm cổng xanh góc trên trái dịch xuống (mean_y >= 24.0px) và cổng dưới phải biến mất -> độ cuộn = 18.5%.
    """
    try:
        h, w = crop_bgr.shape[:2]
        if h < 95 or w < 115:
            return 0.0
        hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
        y0_tl = int(h * 0.15)
        tl_cyan = cv2.inRange(
            hsv[y0_tl : int(h * 0.45), int(w * 0.06) : int(w * 0.25)],
            np.array([88, 90, 135]),
            np.array([116, 255, 255]),
        )
        br_cyan = cv2.inRange(
            hsv[int(h * 0.76) : int(h * 0.98), int(w * 0.77) : int(w * 0.99)],
            np.array([88, 90, 135]),
            np.array([116, 255, 255]),
        )
        ys, _ = np.where(tl_cyan > 0)
        if len(ys) >= 6 and float(np.mean(ys + y0_tl)) >= (h * 0.224) and int((br_cyan > 0).sum()) < 2:
            return 18.5
    except Exception:
        pass
    return 0.0


def scan_minimap_room(crop_bgr: np.ndarray, dot_x_pct: float, raw_y_pct: float, norm_y_pct: float | None = None) -> dict:
    """
    Quét TRỰC TIẾP trên ảnh minimap hiện tại: từ chấm vàng đi sang trái / phải theo mặt bục (bám theo dốc) cho
    tới khi hết bục. Trả về {'LEFT': %, 'RIGHT': %} = chỗ trống còn lại mỗi phía (theo % chiều rộng minimap).
    Chính xác hơn tọa độ bục ước lượng sẵn (bục dốc, bục nối nhau).
    """
    eff_y = raw_y_pct if norm_y_pct is None else norm_y_pct
    # Tầng 1 (đáy bản đồ, norm_y >= 73.5%): mặt đất liền mạch từ vách trái (5%) tới vách phải (95%), không có hố rơi
    if eff_y >= 73.5:
        return {
            "LEFT": round(max(0.0, dot_x_pct - 6.5), 1),
            "RIGHT": round(max(0.0, 86.5 - dot_x_pct), 1),
        }
    dot_y_pct = raw_y_pct
    h, w = crop_bgr.shape[:2]
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    bg_v = float(np.median(hsv[4:-4, 4:-4, 2]))
    thr = max(78.0, min(125.0, bg_v + 20.0))
    plat = (hsv[:, :, 2] > thr) & (hsv[:, :, 1] < 130)
    plat[:3] = False
    plat[-3:] = False
    plat[:, :3] = False
    plat[:, -3:] = False
    x0 = int(round(dot_x_pct / 100.0 * w))
    y0 = int(round(dot_y_pct / 100.0 * h))
    out = {}
    for name, step in (("LEFT", -1), ("RIGHT", 1)):
        y_ref = y0 + 4
        x, cols, gap = x0, 0, 0
        while 3 <= x + step < w - 3:
            x += step
            lo, hi = max(0, y_ref - 4), min(h, y_ref + 8)
            ys = np.where(plat[lo:hi, x])[0]
            if len(ys):
                y_ref = lo + int(ys[0])
                cols += 1 + gap
                gap = 0
            else:
                gap += 1
                if gap > 3:
                    break
        out[name] = round(cols / w * 100.0, 1)
    return out


def detect_platforms(crop_bgr: np.ndarray) -> list:
    """
    Quét tự động các bục đứng trên ảnh minimap (hỗ trợ cả map tuyết sáng lẫn map hầm mỏ tối).
    """
    h, w = crop_bgr.shape[:2]
    if h < 10 or w < 20:
        return []
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    hsv[:3, :] = 0
    hsv[-3:, :] = 0
    hsv[:, :3] = 0
    hsv[:, -3:] = 0

    # Ngưỡng sáng thích nghi theo độ tối của nền Minimap (nền hầm mỏ V~57 -> ngưỡng V>78; nền tuyết -> V>120)
    bg_v = float(np.median(hsv[4:-4, 4:-4, 2]))
    thresh_v = max(78.0, min(125.0, bg_v + 20.0))

    mask = ((hsv[:, :, 2] > thresh_v) & (hsv[:, :, 1] < 130)).astype(np.uint8) * 255
    k_w = max(4, int(w * 0.04))
    horiz = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((2, k_w), np.uint8))
    contours, _ = cv2.findContours(horiz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    found = []
    for c in contours:
        bx, by, bw, bh = cv2.boundingRect(c)
        if bw < max(7, k_w):
            continue
        cols = mask[by : by + bh, bx : bx + bw]
        tops = [int(np.argmax(cols[:, i] > 0)) for i in range(cols.shape[1]) if cols[:, i].any()]
        if not tops:
            continue
        n_t = len(tops)
        y_left_px = by + float(np.median(tops[: max(1, n_t // 3)]))
        y_right_px = by + float(np.median(tops[max(0, 2 * n_t // 3) :]))
        y_px = by + float(np.median(tops))

        x1_pct = round(bx / w * 100.0, 1)
        x2_pct = round((bx + bw) / w * 100.0, 1)
        y_pct = round(y_px / h * 100.0, 1)
        y_l_pct = round(y_left_px / h * 100.0, 1)
        y_r_pct = round(y_right_px / h * 100.0, 1)

        if y_pct > 85.0 and (x2_pct - x1_pct) < 12.0:
            continue
        tier = 4 if y_pct < 36 else (3 if y_pct < 58 else (2 if y_pct < 80 else 1))
        item = {
            "name": f"Bục Tầng {tier} (Y={y_pct}%)",
            "x1": x1_pct,
            "x2": x2_pct,
            "y": y_pct,
            "tier": tier,
            "narrow": (x2_pct - x1_pct) < 15.0,
        }
        if abs(y_r_pct - y_l_pct) >= 4.0:
            item["y_left"] = y_l_pct
            item["y_right"] = y_r_pct
        found.append(item)

    found.sort(key=lambda p: (p["y"], p["x1"]))
    return found


def detect_minimap_rect(frame_bgr: np.ndarray):
    """Tự dò khung ảnh minimap (vùng tối có viền sáng) ở góc trên trái."""
    fh, fw = frame_bgr.shape[:2]
    rw, rh = int(fw * 0.30), int(fh * 0.38)
    region = frame_bgr[0:rh, 0:rw]
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    dark = (gray < 110).astype(np.uint8) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best, best_area = None, 0
    min_w, min_h = int(fw * 0.07), int(fh * 0.05)
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        area = w * h
        aspect = w / max(1, h)
        fill = cv2.contourArea(c) / max(1, area)
        if x + w >= rw - 2 or y + h >= rh - 2 or y <= 1:
            continue
        if not (w >= min_w and h >= min_h and 0.85 <= aspect <= 4.5 and fill > 0.6):
            continue
        pad = 3
        x0, y0 = max(0, x - pad), max(0, y - pad)
        x1, y1 = min(rw, x + w + pad), min(rh, y + h + pad)
        ring = np.ones((y1 - y0, x1 - x0), bool)
        ring[(y - y0) : (y - y0) + h, (x - x0) : (x - x0) + w] = False
        if ring.sum() == 0 or gray[y0:y1, x0:x1][ring].mean() < 140:
            continue
        if area > best_area:
            best, best_area = (x, y, w, h), area
    return best


def _find_medal(hsv: np.ndarray, sx: float, sy: float):
    """Tìm bảng huân chương hồng '수련기사' ngay dưới chân nhân vật (mỏ neo định vị nhân vật chắc chắn nhất)."""
    mask = cv2.inRange(hsv, np.array([160, 85, 135]), np.array([180, 215, 250]))
    mask[: int(150 * sy), :] = 0
    mask[int(624 * sy) :, :] = 0
    mask[: int(205 * sy), : int(215 * sx)] = 0
    mask[int(150 * sy) : int(215 * sy), int(800 * sx) :] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, max(3, int(15 * sx))), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best, best_area = None, 0.0
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        rw, rh = w / sx, h / sy
        if not (18 <= rw <= 62 and 8 <= rh <= 15 and rw / max(1.0, rh) >= 2.1):
            continue
        fill = cv2.contourArea(c) / max(1.0, float(w * h))
        if fill < 0.50:          # mây đỏ trên trời có độ lấp đầy thấp (~0.45), huân chương ~0.75 (kể cả khi bị trỏ chuột che)
            continue
        v_mean = float(hsv[y : y + h, x : x + w, 2][mask[y : y + h, x : x + w] > 0].mean())
        if v_mean < 165:
            continue
        # Loại trừ tab màu hồng ('II', nút '매크로') của bảng SKILL INVENTORY / UI trắng:
        fh, fw = hsv.shape[:2]
        ux0, ux1 = max(0, x - int(35 * sx)), min(fw, x + w + int(20 * sx))
        uy0, uy1 = max(0, y - int(25 * sy)), min(int(625 * sy), y + h + int(15 * sy))
        if uy1 > uy0:
            ui_white = float(((hsv[uy0:uy1, ux0:ux1, 1] < 30) & (hsv[uy0:uy1, ux0:ux1, 2] > 212)).mean())
            if ui_white >= 0.22:
                continue
        gx0, gx1 = max(0, x - int(10 * sx)), min(fw, x + w + int(10 * sx))
        gy0, gy1 = max(0, y - int(3 * sy)), min(fh, y + h + int(3 * sy))
        gold_wing = float(
            (cv2.inRange(hsv[gy0:gy1, gx0:gx1], np.array([10, 115, 120]), np.array([32, 255, 255])) > 0).mean()
        )
        if gold_wing < 0.03:
            continue
        area = float(w * h)
        if area > best_area:
            best, best_area = (x, y, w, h), area
    return best


def detect_screen_player(frame_bgr: np.ndarray, minimap_pos: dict, hsv: np.ndarray | None = None) -> dict:
    """
    Định vị Nhân vật (px, py) trên màn hình chính (chuẩn hóa 1280x720):
    1) Bảng huân chương hồng '수련기사' dưới chân (chính xác nhất), khóa theo vùng camera hợp lệ từ Minimap.
    2) Dơi Tím (Shadow Bat) khi đứng cạnh người (loại trừ lúc dơi bay phóng lên trần hoặc bay xa đánh quái).
    3) Mỏ neo tọa độ Minimap khi huân chương bị quái đứng đè che khuất tạm thời.
    """
    fh, fw = frame_bgr.shape[:2]
    sx, sy = fw / 1280.0, fh / 720.0
    if hsv is None:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

    mm_det = bool(minimap_pos and minimap_pos.get("detected"))
    x_pct = float(minimap_pos.get("x_pct", 50.0)) if mm_det else 50.0
    if mm_det:
        if x_pct < 28.0:
            valid_x0, valid_x1 = 15, 640
        elif x_pct <= 72.0:
            valid_x0, valid_x1 = 340, 940
        else:
            valid_x0, valid_x1 = 560, 1268
    else:
        valid_x0, valid_x1 = 15, 1268

    medal = _find_medal(hsv, sx, sy)
    if medal is not None:
        x, y, w, h = medal
        px = int(round((x + w / 2.0) / sx))
        py = int(round(y / sy)) - 44
        if valid_x0 <= px <= valid_x1 and 240 <= py <= 592:
            return {
                "x": px,
                "y": py,
                "detected": True,
                "source": "MEDAL_TAG",
            }

    mask_bat = cv2.inRange(hsv, np.array([125, 95, 125]), np.array([158, 255, 255]))
    mask_bat[: int(295 * sy), :] = 0
    mask_bat[int(545 * sy) :, :] = 0
    mask_bat[:, : int(valid_x0 * sx)] = 0
    mask_bat[:, int(valid_x1 * sx) :] = 0
    ys, xs = np.where(mask_bat > 0)
    if len(xs) >= int(40 * sx * sy):
        w_span = (np.percentile(xs, 95) - np.percentile(xs, 5)) / sx
        h_span = (np.percentile(ys, 95) - np.percentile(ys, 5)) / sy
        if w_span <= 65 and h_span <= 65:
            px = int(round(float(np.median(xs)) / sx))
            py = min(545, max(350, int(round(float(np.median(ys)) / sy)) + 42))
            if valid_x0 <= px <= valid_x1:
                return {
                    "x": px,
                    "y": py,
                    "detected": True,
                    "source": "SHADOW_BAT",
                }

    if mm_det:
        if x_pct < 28.0:
            est_x = int(round(18.28 * x_pct - 84.6))
        elif x_pct <= 72.0:
            est_x = int(round(5.05 * x_pct + 377.4))
        else:
            est_x = int(round(18.36 * x_pct - 530.1))
        est_x = max(24, min(1256, est_x))
        return {"x": est_x, "y": 465, "detected": True, "source": "MINIMAP_ANCHOR"}

    return {"x": 640, "y": 440, "detected": False, "source": "NOT_FOUND"}


def detect_pet_zones(hsv: np.ndarray, sx: float, sy: float, player_y: int = 440, player_x: int = 640) -> list:
    """
    Định vị pet khỉ 손오공 đi sát chân nhân vật qua BẢNG TÊN màu nâu đỏ đậm phía dưới chúng.
    Chỉ khoanh đúng phần thân pet (x±12px, y-54..y+8px) trong bán kính quanh nhân vật,
    tuyệt đối KHÔNG che mất Con Dơi (플라이아이) bay phía trên đầu pet!
    """
    fh, fw = hsv.shape[:2]
    mask = cv2.bitwise_or(
        cv2.inRange(hsv, np.array([0, 110, 40]), np.array([10, 235, 140])),
        cv2.inRange(hsv, np.array([168, 110, 40]), np.array([180, 235, 140])),
    )
    mask[: int(220 * sy), :] = 0
    mask[int(575 * sy) :, :] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, max(3, int(9 * sx))), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    zones = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        rw, rh = w / sx, h / sy
        tag_x_720 = (x + w / 2.0) / sx
        tag_y_720 = y / sy
        if (
            abs(tag_x_720 - player_x) <= 210
            and player_y - 85 <= tag_y_720 <= player_y + 115
            and 18 <= rw <= 48
            and 7 <= rh <= 18
            and rw / max(1.0, rh) >= 1.8
        ):
            roi_tag = hsv[y : y + h, x : x + w]
            txt_ratio = float(((roi_tag[:, :, 1] < 95) & (roi_tag[:, :, 2] > 185)).mean()) if roi_tag.size else 0.0
            if txt_ratio >= 0.12:
                x0 = max(0, x - int(8 * sx))
                x1 = min(fw, x + w + int(8 * sx))
                y0 = max(0, y - int(48 * sy))
                y1 = min(fh, y + h + int(6 * sy))
                zones.append((x0, y0, x1, y1))
    return zones


def detect_template_mobs(frame_bgr: np.ndarray, templates: list, pet_zones: list, thr: float = 0.66) -> list:
    """
    Nhận diện quái bằng MẪU (template) do người dùng 'Học Quái' (và mẫu có sẵn): so khớp cả bản lật trái/phải.
    Tối ưu tốc độ cao (quét ở tỷ lệ 0.5x ~ 640x360 chỉ mất <8ms/khung hình) để giữ tốc độ Vision 20-30 FPS.
    Trả về danh sách {name, cx, cy, w, h, score} theo hệ 1280x720.
    """
    if not templates:
        return []
    fh, fw = frame_bgr.shape[:2]
    sx, sy = fw / 1280.0, fh / 720.0
    frame = frame_bgr if (fw, fh) == (1280, 720) else cv2.resize(frame_bgr, (1280, 720))
    gray_small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (640, 360), interpolation=cv2.INTER_AREA)
    hits = []
    for t in templates:
        tg = t["gray"]
        th_, tw_ = tg.shape[:2]
        if th_ < 10 or tw_ < 10 or th_ >= 720 or tw_ >= 1280:
            continue
        ts = t.get("gray_small")
        if ts is None:
            ts = cv2.resize(tg, (max(5, tw_ // 2), max(5, th_ // 2)), interpolation=cv2.INTER_AREA)
            t["gray_small"] = ts
        t_thr = max(thr, 0.78) if str(t.get("name", "")).upper().startswith("FLY") else thr
        for flip in (False, True):
            tt = cv2.flip(ts, 1) if flip else ts
            res = cv2.matchTemplate(gray_small, tt, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.where(res >= t_thr)
            for yy, xx in zip(ys, xs):
                hits.append((float(res[yy, xx]), int(xx * 2), int(yy * 2), tw_, th_, t["name"]))
    hits.sort(reverse=True)
    kept = []
    for sc, x, y, w, h, name in hits:
        cx, cy = x + w // 2, y + h // 2
        # vùng giao diện cố định (minimap, khung chat, panel quest, thanh kỹ năng, icon góc phải)
        if (cx < 215 and cy < 205) or (cx < 575 and cy > 556) or cy > 640:
            continue
        if cx > 900 and 140 < cy < 215:
            continue
        if cx > 1085 and cy < 115:
            continue
        if cx > 920 and cy > 628:
            continue
        if any(z[0] <= cx * sx <= z[2] and z[1] <= cy * sy <= z[3] for z in pet_zones):
            continue
        if any(abs(cx - k["cx"]) < max(w, k["w"]) * 0.6 and abs(cy - k["cy"]) < max(h, k["h"]) * 0.6 for k in kept):
            continue
        kept.append({"name": name, "cx": cx, "cy": cy, "w": w, "h": h, "score": round(sc, 2)})
        if len(kept) >= 12:
            break
    return kept


def detect_screen_ropes(frame_bgr: np.ndarray, player_screen: dict, hsv: np.ndarray | None = None) -> list:
    """
    Nhận diện DÂY THỪNG leo được trên màn hình chính (chuẩn hóa 1280x720): vạch dọc mảnh (<=9px), dài (>=60px),
    màu nâu-be, đã loại xà gỗ (khối rộng), khung chat, minimap và bảng tên pet.
    Trả về [{"x", "y0", "y1"}] theo hệ 1280x720.
    """
    fh, fw = frame_bgr.shape[:2]
    sx, sy = fw / 1280.0, fh / 720.0
    if hsv is None:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([6, 40, 90]), np.array([26, 175, 215]))
    mask[: int(20 * sy), :] = 0
    mask[int(640 * sy) :, :] = 0
    mask[: int(210 * sy), : int(215 * sx)] = 0
    mask[int(540 * sy) :, : int(575 * sx)] = 0           # khung chat
    for (zx0, zy0, zx1, zy1) in detect_pet_zones(hsv, sx, sy, int(player_screen.get("y", 440))):
        mask[zy0:zy1, zx0:zx1] = 0
    wide = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, max(5, int(11 * sx))), np.uint8))
    wide = cv2.dilate(wide, np.ones((3, max(3, int(5 * sx))), np.uint8))
    thin = cv2.bitwise_and(mask, cv2.bitwise_not(wide))
    vert = cv2.morphologyEx(thin, cv2.MORPH_CLOSE, np.ones((max(3, int(9 * sy)), 1), np.uint8))
    vert = cv2.morphologyEx(vert, cv2.MORPH_OPEN, np.ones((max(10, int(55 * sy)), 1), np.uint8))
    cnts, _ = cv2.findContours(vert, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    ropes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if h / sy >= 60 and w / sx <= 9:
            ropes.append({"x": int(round((x + w / 2.0) / sx)), "y0": int(round(y / sy)), "y1": int(round((y + h) / sy))})
    ropes.sort(key=lambda r: r["x"])
    # gộp các đoạn cùng 1 sợi dây bị ngắt quãng (cùng x +-6px)
    merged = []
    for r in ropes:
        if merged and abs(merged[-1]["x"] - r["x"]) <= 6:
            merged[-1]["y0"] = min(merged[-1]["y0"], r["y0"])
            merged[-1]["y1"] = max(merged[-1]["y1"], r["y1"])
        else:
            merged.append(dict(r))
    return merged


def detect_screen_monsters(
    frame_bgr: np.ndarray,
    player_screen: dict,
    templates=None,
    color_rules=("ZOMBIE",),
    hsv: np.ndarray | None = None,
) -> list[dict]:
    """
    Nhận diện Quái vật trực tiếp trên màn hình chính (quy chuẩn 1280x720):
    1) Quái Dơi Mắt [플라이아이 - Fly-Eye] tại Map 폐광3 (con mắt tròn trắng + cánh dơi nâu đồng)
    2) Quái Zombie [마이너 좀비 / 쿨리좀비] tại Map 폐광3 & 죽은나무의숲4 (màu da xanh xám đặc trưng)
    """
    fh, fw = frame_bgr.shape[:2]
    sx, sy = fw / 1280.0, fh / 720.0
    if hsv is None:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

    px = int(player_screen.get("x", 640))
    py = int(player_screen.get("y", 440))
    monsters = []
    if not player_screen.get("detected", True):
        return []   # chưa định vị được nhân vật thì không tính khoảng cách / hướng quái
    pet_zones = detect_pet_zones(hsv, sx, sy, py, px)

    # --- BƯỚC 1: Nhận diện Dơi Mắt (플라이아이 - Fly-Eye) đặc trưng của Hầm Mỏ 폐광3 ---
    white_eye = cv2.inRange(hsv, np.array([0, 0, 188]), np.array([180, 55, 255]))
    white_eye[: int(200 * sy), : int(200 * sx)] = 0
    white_eye[: int(190 * sy), int(900 * sx) :] = 0
    white_eye[int(260 * sy) : int(355 * sy), : int(95 * sx)] = 0
    white_eye[int(555 * sy) :, :] = 0
    white_eye[int(500 * sy) :, : int(550 * sx)] = 0  # Khung chat góc dưới trái
    for (zx0, zy0, zx1, zy1) in pet_zones:
        white_eye[zy0:zy1, zx0:zx1] = 0

    brown_wing = cv2.inRange(hsv, np.array([6, 80, 40]), np.array([26, 255, 215]))
    yellow_hat_mask = cv2.inRange(hsv, np.array([15, 155, 175]), np.array([35, 255, 255]))
    cnts_eye, _ = cv2.findContours(white_eye, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if "FLY_EYE" not in color_rules:
        cnts_eye = []
    for c in cnts_eye:
        x, y, w, h = cv2.boundingRect(c)
        rw, rh = w / sx, h / sy
        aspect = rw / max(1.0, rh)
        if 5.5 <= rw <= 12.5 and 5.2 <= rh <= 12.0 and 0.68 <= aspect <= 1.50:
            # 1) Viền 4px quanh con ngươi trắng của Dơi thật là thân/mí mắt nâu sẫm (không dính dải tuyết/đá trắng trên mặt bục)
            rx0, ry0 = max(0, x - int(4 * sx)), max(0, y - int(4 * sy))
            rx1, ry1 = min(fw, x + w + int(4 * sx)), min(fh, y + h + int(4 * sy))
            ring = np.ones((ry1 - ry0, rx1 - rx0), bool)
            ring[(y - ry0) : (y - ry0) + h, (x - rx0) : (x - rx0) + w] = False
            rhsv = hsv[ry0:ry1, rx0:rx1][ring]
            snow_ring = float(((rhsv[:, 1] < 55) & (rhsv[:, 2] > 150)).mean()) if len(rhsv) else 1.0
            if snow_ring >= 0.06:
                continue
            # 2) Loại trừ mũ bảo hộ vàng trên trán Zombie (yhat >= 0.14) nhưng không loại nhầm khi Dơi bay ngang qua pet khỉ
            yh0, yh1 = max(0, y - int(15 * sy)), min(fh, y + int(3 * sy))
            xh0, xh1 = max(0, x - int(12 * sx)), min(fw, x + w + int(12 * sx))
            if float((yellow_hat_mask[yh0:yh1, xh0:xh1] > 0).mean()) >= 0.12:
                continue
            x0, y0 = max(0, x - int(22 * sx)), max(0, y - int(18 * sy))
            x1, y1 = min(fw, x + w + int(22 * sx)), min(fh, y + h + int(22 * sy))
            wing_ratio = float((brown_wing[y0:y1, x0:x1] > 0).mean())
            ex0, ex1 = max(0, x - int(40 * sx)), min(fw, x + w + int(40 * sx))
            ey0, ey1 = max(0, y - int(18 * sy)), min(fh, y + h + int(24 * sy))
            left_w = float((brown_wing[ey0:ey1, ex0:x] > 0).mean()) if x > ex0 else 0.0
            right_w = float((brown_wing[ey0:ey1, x + w : ex1] > 0).mean()) if ex1 > x + w else 0.0
            pupil = float((hsv[y : y + h, x : x + w, 2] < 138).mean())
            eye_vmax = int(hsv[y : y + h, x : x + w, 2].max())
            if (
                eye_vmax >= 228
                and wing_ratio >= 0.22
                and left_w >= 0.10
                and right_w >= 0.10
                and (left_w + right_w) >= 0.30
                and 0.08 <= pupil <= 0.50
            ):
                cx = int(round((x + w / 2.0) / sx))
                cy = int(round((y + h / 2.0) / sy))
                dx = cx - px
                dy = cy - py
                # Chỉ loại đúng vùng đầu/nón lá của chính nhân vật (abs(dx) <= 38) và dơi không bao giờ nằm dưới chân nhân vật (dy > 12 khi gần)
                if (abs(dx) <= 38 and -54 <= dy <= 38) or (abs(dx) < 160 and dy > 12):
                    continue
                bx, by = max(0, cx - 32), max(0, cy - 26)
                bw, bh = 64, 52
                monsters.append({
                    "type": "FLY_EYE",
                    "x": bx,
                    "y": by,
                    "w": bw,
                    "h": bh,
                    "cx": cx,
                    "cy": cy,
                    "dx": dx,
                    "dy": dy,
                    "dist_px": abs(dx),
                    "same_floor": -118 <= dy <= 45,
                })

    # --- BƯỚC 2: Nhận diện Zombie (마이너 좀비 / 쿨리좀비) ---
    sage_skin = cv2.inRange(hsv, np.array([33, 28, 120]), np.array([52, 105, 215]))
    sage_skin[: int(195 * sy), : int(205 * sx)] = 0
    sage_skin[: int(185 * sy), int(1060 * sx) :] = 0
    sage_skin[int(175 * sy) : int(220 * sy), int(910 * sx) : int(1120 * sx)] = 0
    sage_skin[int(275 * sy) : int(365 * sy), : int(95 * sx)] = 0
    sage_skin[int(560 * sy) :, :] = 0
    for (zx0, zy0, zx1, zy1) in pet_zones:
        sage_skin[zy0:zy1, zx0:zx1] = 0

    k = np.ones((max(3, int(9 * sx)), max(3, int(9 * sy))), np.uint8)
    closed = cv2.morphologyEx(sage_skin, cv2.MORPH_CLOSE, k)
    cnts_z, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if "ZOMBIE" not in color_rules:
        cnts_z = []
    min_area = 85.0 * sx * sy

    for c in cnts_z:
        if cv2.contourArea(c) < min_area:
            continue
        x, y, w, h = cv2.boundingRect(c)
        rx, ry = int(round(x / sx)), int(round(y / sy))
        rw, rh = int(round(w / sx)), int(round(h / sy))
        bx, by = max(0, rx - 8), max(0, ry - 12)
        bw, bh = min(1280 - bx, rw + 16), min(720 - by, max(rh + 28, 68))
        cx, cy = bx + bw // 2, by + bh // 2
        if abs(cx - px) < 16 and abs(cy - py) < 26:
            continue
        dx = cx - px
        dy = cy - py
        monsters.append({
            "type": "ZOMBIE",
            "x": bx,
            "y": by,
            "w": bw,
            "h": bh,
            "cx": cx,
            "cy": cy,
            "dx": dx,
            "dy": dy,
            "dist_px": abs(dx),
            "same_floor": abs(dy) <= 95,
        })

    # --- BƯỚC 2b: Zombie Thợ Mỏ (마이너 좀비) ở 폐광3: mũ bảo hộ sọc cam + da xanh nhạt ngay bên dưới mũ ---
    if "MINER_ZOMBIE" in color_rules:
        hat = cv2.inRange(hsv, np.array([12, 170, 150]), np.array([24, 255, 255]))
        skin = cv2.inRange(hsv, np.array([37, 38, 115]), np.array([58, 120, 235]))
        hat[: int(205 * sy), : int(215 * sx)] = 0
        hat[: int(195 * sy), int(900 * sx) :] = 0
        hat[int(250 * sy) : int(365 * sy), : int(95 * sx)] = 0
        hat[int(625 * sy) :, :] = 0
        for (zx0, zy0, zx1, zy1) in pet_zones:
            hat[zy0:zy1, zx0:zx1] = 0
        hat = cv2.morphologyEx(hat, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cnts_h, _ = cv2.findContours(hat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts_h:
            x, y, w, h = cv2.boundingRect(c)
            rw, rh = w / sx, h / sy
            if not (18 <= rw <= 50 and 7 <= rh <= 22 and rw / max(1.0, rh) >= 1.5):
                continue
            # vùng da mặt ngay dưới mũ
            x0, x1 = max(0, x - int(6 * sx)), min(fw, x + w + int(6 * sx))
            y0, y1 = min(fh, y + h), min(fh, y + h + int(32 * sy))
            skin_px = int((skin[y0:y1, x0:x1] > 0).sum())
            cx = int(round((x + w / 2.0) / sx))
            cy = int(round((y + h / 2.0) / sy)) + 22
            dx, dy = cx - px, cy - py
            if abs(dx) < 18 and abs(dy) < 28:
                continue
            in_pet = any(z[0] <= cx * sx <= z[2] and z[1] <= cy * sy <= z[3] for z in pet_zones)
            if in_pet or skin_px < int(75 * sx * sy):
                continue
            monsters.append({
                "type": "MINER_ZOMBIE",
                "x": max(0, cx - 32), "y": max(0, cy - 42), "w": 64, "h": 84,
                "cx": cx, "cy": cy, "dx": dx, "dy": dy,
                "dist_px": abs(dx), "same_floor": -108 <= dy <= 48,
            })

    # --- BƯỚC 2c: luật mũ LỎNG (mũ tối màu / bị che / 2 zombie chồng nhau). Chặt hơn bằng: mũ rộng <=66px,
    #     có nhiều da xanh bên dưới (>=135px, S>=35 để không nhầm viền đá xám dưới khung gỗ) ---
    if "MINER_ZOMBIE" in color_rules:
        hat2 = cv2.inRange(hsv, np.array([11, 145, 130]), np.array([25, 255, 255]))
        skin2 = cv2.inRange(hsv, np.array([37, 38, 115]), np.array([58, 120, 235]))
        hat2[: int(205 * sy), : int(215 * sx)] = 0
        hat2[: int(195 * sy), int(900 * sx) :] = 0
        hat2[int(250 * sy) : int(365 * sy), : int(95 * sx)] = 0
        hat2[int(625 * sy) :, :] = 0
        for (zx0, zy0, zx1, zy1) in pet_zones:
            hat2[zy0:zy1, zx0:zx1] = 0
        hat2 = cv2.morphologyEx(hat2, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cnts_h2, _ = cv2.findContours(hat2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts_h2:
            x, y, w, h = cv2.boundingRect(c)
            rw, rh = w / sx, h / sy
            if not (16 <= rw <= 66 and 8 <= rh <= 34 and rw / max(1.0, rh) >= 1.4):
                continue
            x0, x1 = max(0, x - int(6 * sx)), min(fw, x + w + int(6 * sx))
            y0, y1 = min(fh, y + h), min(fh, y + h + int(34 * sy))
            if int((skin2[y0:y1, x0:x1] > 0).sum()) < int(135 * sx * sy):
                continue
            cx = int(round((x + w / 2.0) / sx))
            cy = int(round((y + h / 2.0) / sy)) + 22
            dx, dy = cx - px, cy - py
            if abs(dx) < 18 and abs(dy) < 28:
                continue
            if any(abs(cx - q["cx"]) < 40 and abs(cy - q["cy"]) < 50 for q in monsters):
                continue
            # luật lỏng dễ nhầm với băng đô vàng + lông cam của pet khỉ 손오공 -> bỏ qua trong vùng pet
            if any(z[0] <= cx * sx <= z[2] and z[1] <= cy * sy <= z[3] for z in pet_zones):
                continue
            monsters.append({
                "type": "MINER_ZOMBIE",
                "x": max(0, cx - 32), "y": max(0, cy - 42), "w": 64, "h": 84,
                "cx": cx, "cy": cy, "dx": dx, "dy": dy,
                "dist_px": abs(dx), "same_floor": -108 <= dy <= 48,
            })

    # --- BƯỚC 2d: BẢNG TÊN QUÁI (chữ vàng "Lv.XX" + chữ trắng tên quái trên nền đen) - hiện khi quái đang giao tranh ---
    ymask = cv2.inRange(hsv, np.array([26, 110, 140]), np.array([36, 255, 255]))
    ymask[: int(205 * sy), : int(215 * sx)] = 0
    ymask[: int(195 * sy), int(900 * sx) :] = 0
    ymask[int(625 * sy) :, :] = 0
    # Loại trừ cánh vàng của huân chương hồng '수련기사' dưới chân nhân vật
    medal_pink = cv2.dilate(
        cv2.inRange(hsv, np.array([158, 80, 130]), np.array([180, 225, 255])),
        np.ones((max(5, int(11 * sy)), max(9, int(25 * sx))), np.uint8),
    )
    ymask[medal_pink > 0] = 0
    for (zx0, zy0, zx1, zy1) in pet_zones:
        ymask[zy0:zy1, zx0:zx1] = 0
    ydil = cv2.dilate(ymask, np.ones((5, max(5, int(13 * sx))), np.uint8))
    cnts_l, _ = cv2.findContours(ydil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    value = hsv[:, :, 2]
    sat = hsv[:, :, 1]
    for c in cnts_l:
        x, y, w, h = cv2.boundingRect(c)
        rw, rh = w / sx, h / sy
        if not (62 <= rw <= 185 and 12 <= rh <= 22 and rw / max(1.0, rh) >= 3.4):
            continue
        y0, y1, x0, x1 = max(0, y - 3), min(fh, y + h + 3), max(0, x - 3), min(fw, x + w + int(45 * sx))
        if float((value[y0:y1, x0:x1] < 55).mean()) < 0.42:
            continue
        if int((ymask[y : y + h, x : x + w] > 0).sum()) < int(35 * sx * sy):
            continue
        # Bảng tên quái thật có chữ trắng tên quái nằm cùng dòng với "Lv.XX" (đèn cần cẩu / vân mây pet không có)
        if int(((sat[y0:y1, x0:x1] < 42) & (value[y0:y1, x0:x1] > 185)).sum()) < int(18 * sx * sy):
            continue
        cx = int(round((x + w / 2.0) / sx))
        cy = int(round(y / sy)) - 34          # bảng tên nằm dưới chân quái -> thân quái nằm phía trên
        dx, dy = cx - px, cy - py
        if abs(dx) <= 42 and -20 <= dy <= 68:
            continue
        if any(z[0] <= cx * sx <= z[2] and z[1] <= cy * sy <= z[3] for z in pet_zones):
            continue
        if any(abs(cx - q["cx"]) < 55 and abs(cy - q["cy"]) < 75 for q in monsters):
            continue
        bx_t, by_t = max(0, int((cx - 28) * sx)), max(0, int((cy - 24) * sy))
        ex_t, ey_t = min(fw, int((cx + 28) * sx)), min(fh, int((cy + 20) * sy))
        wing_abv = float((brown_wing[by_t:ey_t, bx_t:ex_t] > 0).mean()) if (ey_t > by_t and ex_t > bx_t) else 0.0
        skin_abv = float((sage_skin[by_t:ey_t, bx_t:ex_t] > 0).mean()) if (ey_t > by_t and ex_t > bx_t) else 0.0
        m_type = "FLY_EYE" if ("FLY_EYE" in color_rules and wing_abv >= 0.18 and skin_abv < 0.03) else "MOB_TEN"
        monsters.append({
            "type": m_type,
            "x": max(0, cx - 32), "y": max(0, cy - 42), "w": 64, "h": 84,
            "cx": cx, "cy": cy, "dx": dx, "dy": dy,
            "dist_px": abs(dx), "same_floor": (-118 <= dy <= 45) if m_type == "FLY_EYE" else (-108 <= dy <= 48),
        })

    # --- BƯỚC 3: Quái nhận diện bằng mẫu (template) đã học ---
    for t in detect_template_mobs(frame_bgr, templates or [], pet_zones):
        dx = t["cx"] - px
        dy = t["cy"] - py
        tname = str(t["name"]).upper()[:14]
        if (abs(dx) <= 88 and -72 <= dy <= 60) or (abs(dx) <= 105 and -72 <= dy <= -24):
            continue
        if tname.startswith("FLY") and abs(dx) < 125 and dy > -4:
            continue
        monsters.append({
            "type": str(t["name"]).upper()[:14],
            "x": max(0, t["cx"] - t["w"] // 2),
            "y": max(0, t["cy"] - t["h"] // 2),
            "w": t["w"],
            "h": t["h"],
            "cx": t["cx"],
            "cy": t["cy"],
            "dx": dx,
            "dy": dy,
            "dist_px": abs(dx),
            "same_floor": (-118 <= dy <= 45) if tname.startswith("FLY") else (-108 <= dy <= 48),
            "score": t["score"],
        })

    # Gộp các phát hiện trùng nhau (cùng 1 con quái bị bắt bởi cả luật màu lẫn mẫu): ưu tiên bản luật màu
    uniq = []
    for mo in sorted(monsters, key=lambda q: ("score" in q, -q.get("score", 0))):
        if any(abs(mo["cx"] - u_["cx"]) < 45 and abs(mo["cy"] - u_["cy"]) < 60 for u_ in uniq):
            continue
        uniq.append(mo)
    monsters = uniq

    monsters.sort(key=lambda m: (not m["same_floor"], m["dist_px"]))
    return monsters


def detect_captcha_popup(frame_bgr: np.ndarray) -> bool:
    """
    Nhận diện hộp thoại Captcha / Máy phát hiện nói dối (거짓말탐지기 / Verification Modal)
    hiển thị ở vùng giữa màn hình khi đang ở trong Map.
    Loại trừ màn hình Chợ/Cash Shop (che mất minimap) và Cửa hàng NPC (상점나가기 có nút xanh lá cây).
    """
    if frame_bgr is None or frame_bgr.size == 0:
        return False
    fh, fw = frame_bgr.shape[:2]
    sx, sy = fw / 1280.0, fh / 720.0

    # 0. Phải đang ở trong Map (khung minimap nền tối V <= 140; nếu đang mở Chợ/Cash Shop toàn màn hình thì V > 150)
    mm = frame_bgr[int(79 * sy) : int(186 * sy), int(5 * sx) : int(129 * sx)]
    if mm.size > 0:
        mm_v = float(np.median(cv2.cvtColor(mm, cv2.COLOR_BGR2HSV)[:, :, 2]))
        if mm_v > 140.0:
            return False

    x0, x1 = int(280 * sx), int(1000 * sx)
    y0, y1 = int(140 * sy), int(530 * sy)
    roi = frame_bgr[y0:y1, x0:x1]
    if roi.size == 0:
        return False
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    # 1. Loại trừ Cửa Hàng NPC (có nút xanh lá "상점나가기" H=28..48, S>=65, V>=150)
    green_btn = cv2.inRange(hsv, np.array([28, 65, 150]), np.array([48, 255, 255]))
    cnts_g, _ = cv2.findContours(green_btn, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if any(40 * sx <= cv2.boundingRect(c)[2] <= 130 * sx and 14 * sy <= cv2.boundingRect(c)[3] <= 38 * sy for c in cnts_g):
        return False

    # 2. Tìm nút bấm màu cam đặc trưng của hộp thoại Maple ("확인" / "취소": H=8..25, S>=110, V>=170)
    orange_btn = cv2.inRange(hsv, np.array([8, 110, 170]), np.array([25, 255, 255]))
    cnts_o, _ = cv2.findContours(orange_btn, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    orange_rects = [
        cv2.boundingRect(c)
        for c in cnts_o
        if 32 * sx <= cv2.boundingRect(c)[2] <= 120 * sx and 13 * sy <= cv2.boundingRect(c)[3] <= 40 * sy
    ]
    if not orange_rects:
        return False

    # 3. Kiểm tra bảng hộp thoại Captcha đặc (kích thước 180..520 x 100..340, độ lấp đầy >=0.62) chứa nút cam
    panel_mask = cv2.inRange(hsv, np.array([0, 0, 175]), np.array([180, 75, 255]))
    cnts_p, _ = cv2.findContours(panel_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts_p:
        px, py, pw, ph = cv2.boundingRect(c)
        if not (180 * sx <= pw <= 520 * sx and 100 * sy <= ph <= 340 * sy):
            continue
        fill = cv2.contourArea(c) / max(1.0, float(pw * ph))
        if fill < 0.62:
            continue
        density = float((panel_mask[py : py + ph, px : px + pw] > 0).mean())
        if density < 0.60:
            continue
        if any(
            px - 8 <= ox and ox + ow <= px + pw + 8 and py + 35 <= oy and oy + oh <= py + ph + 16
            for ox, oy, ow, oh in orange_rects
        ):
            return True
    return False

