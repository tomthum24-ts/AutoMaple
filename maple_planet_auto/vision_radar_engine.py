import io
import os
import json
import time
import ctypes
import base64
import random
import winsound
import threading
import subprocess
import unicodedata
from datetime import datetime

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _ascii_label(text: str) -> str:
    s = text.replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
import cv2
import mss
import numpy as np
import requests

from hardware_controller import LeonardoHardwareController
import map_profile as mp


# Tọa độ ROI bên dưới được định nghĩa theo độ phân giải THAM CHIẾU 1280x720.
# Khi người dùng chọn độ phân giải khác, tool tự co giãn ROI tương ứng.
REF_WIDTH, REF_HEIGHT = 1280, 720

RESOLUTION_PRESETS = {
    "AUTO": (1280, 720),
    "1024x576": (1024, 576),
    "1280x720": (1280, 720),
    "1366x768": (1366, 768),
    "1600x900": (1600, 900),
    "1920x1080": (1920, 1080),
    "2560x1440": (2560, 1440),
    "3840x2160": (3840, 2160),
}

SAMPLE_SCREENSHOT_PATH = (
    r"C:\Users\GoKu\.gemini\antigravity\brain\efd73c24-4519-4fd8-81e6-adcd75be5943"
    r"\.user_uploaded\media_1794099179843_20ffd995.jpg"
)

DEFAULT_CONFIG = {
    "com_port": "AUTO",
    "resolution": "AUTO",
    "capture_mode": "SCREEN",          # "SCREEN" (1 PC) or "CAPTURE_CARD" (2 PC via HDMI USB)
    "capture_card_index": 0,
    # Minimap của Maple Planet (khung ảnh bản đồ nhỏ ở góc trên trái), theo hệ 1280x720
    "minimap_roi": {"x": 8, "y": 89, "w": 168, "h": 83},
    "captcha_roi": {"x": 300, "y": 180, "w": 420, "h": 300},
    "keys": {
        "attack": "W",      # Skill chính để farm quái (I/L Sấm Sét / Băng)
        "jump": "ALT",      # Nhảy
        "dash": "E",        # Tốc Biến (Teleport) của Mage I/L
        "loot": "",         # Để trống = không nhặt đồ bằng phím (đã có pet nhặt)
        "buff_1": "",       # Để trống = không tự buff
        "buff_2": "",
    },
    "thresholds": {
        "dash_mode": "TELEPORT",
        "patrol_min_x": 8,
        "patrol_max_x": 92,
        "min_attack_dist_pct": 8,    # Khoảng cách tối thiểu (% minimap) để phóng W không bị đấm gần
        "max_attack_dist_pct": 26,   # Tầm phóng W tối đa (% minimap)
        "min_attack_dist_px": 125,   # Quái gần hơn mức này (px, màn 720p) = áp sát, không xả được W -> mới ALT+E lùi
        "max_attack_dist_px": 365,   # Tầm ngọt phóng W trúng tuyệt đối 100% (px trên màn 720p)
        "auto_lock_platform": True,  # Tự khóa biên trái/phải theo bục đang đứng
        "auto_escape_island": True,  # Tự nhảy ALT+E thoát khỏi các bục đảo nhỏ (như Đảo Giữa T2) sang bãi chính
        "dash_gap_sec": 0.068,       # độ trễ giữa nhấn ALT và nhấn E (giây) chuẩn mượt
        "retreat_target_px": 220,    # đã kích hoạt lùi thì lùi tiếp (ALT+E) cho tới khi cách quái ít nhất ngần này px
        "upper_floor_dwell_sec": 28,   # ở tầng trên (>=2) tối đa bao lâu rồi mới leo tiếp
        "upper_floor_idle_sec": 5,     # vắng quái bao lâu ở tầng trên thì leo tiếp
        "upper_floor_climb": True,     # leo dây liên tục qua toàn bộ các tầng (T1 -> T2 -> T3 -> T4)
        "attack_anim_sec": 0.30,     # sau khi ném W phải chờ animation xong (giây) thì ALT mới nhảy được
        "tier_dwell_sec": 25,        # Cày tối đa bao nhiêu giây mỗi tầng rồi đổi tầng (chế độ Chạy Vòng Tầng)
        "no_mob_dwell_sec": 1.8,     # Không thấy quái cùng tầng quá số giây này thì đổi tầng sớm
        "buff_interval_sec": 140,
        "red_is_stranger": False,    # Chấm đỏ trên minimap là QUÁI / CỔNG, không phải người lạ
        "stranger_pause": True,
        "sound_alarm": True,
    },
    "hotkeys": {
        "start": "F1",    # phím tắt CHẠY auto (bấm ở bất cứ đâu, kể cả đang trong game)
        "stop": "F2",     # phím tắt DỪNG auto ngay lập tức
    },
    "active_map": "ham_mo_3",
    "map_profiles": {
        "ham_mo_3": json.loads(json.dumps(mp.PRESET_HAM_MO_3)),
        "rung_cay_chet_4": json.loads(json.dumps(mp.PRESET_RUNG_CAY_CHET_4)),
    },
    "telegram": {
        "bot_token": "",
        "chat_id": "",
        "enabled": False,
    },
}

MAP_PRESETS = {
    "ham_mo_3": mp.PRESET_HAM_MO_3,
    "rung_cay_chet_4": mp.PRESET_RUNG_CAY_CHET_4,
}

KOREAN_QUICK_REPLIES = [
    {"id": "spot_taken", "kr": "네 자리요 ㅎㅎ", "vi": "Ừ bãi này có người đang train nhé haha"},
    {"id": "was_distracted", "kr": "잠깐 폰 보느라 못 봤네요 죄송~", "vi": "Nãy mải nhìn điện thoại xíu không để ý, xin lỗi nha~"},
    {"id": "cheer", "kr": "네 수고하세요~ 득템하세요!", "vi": "Ok chúc bạn cày vui vẻ, rớt nhiều đồ ngon nhé!"},
    {"id": "not_macro", "kr": "매크로 아니에요 ㅋㅋ 사냥중입니다", "vi": "Không phải macro đâu haha, mình đang cày tay mà"},
    {"id": "change_ch", "kr": "아 네 제가 채널 이동할게요~", "vi": "À ok để mình đổi sang kênh khác cho~"},
]


class MaplePlanetEngine:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = self.load_config()
        self.hw = LeonardoHardwareController(port=self.config.get("com_port", "AUTO"))
        self.hw.connect()

        self.running = False
        self.paused_by_radar = False
        self.current_playbook = "READY_WAITING"
        self.patrol_dir = "RIGHT"
        self.player_pos = {"x_pct": 48.0, "y_pct": 45.7, "detected": False}
        self.player_screen = {"x": 669, "y": 469, "detected": False, "source": "DEFAULT"}
        self.current_plat_name = "Chưa xác định"
        self.tier_cur = None
        self.tier_since = time.time()
        self.last_mob_seen = time.time()
        self.cycle_dir = "DOWN"
        self.transit_tries = 0
        self.last_throw_dir = None      # hướng phóng W gần nhất (để vẽ lên preview)
        self.facing_dir = None          # hướng mặt thực tế hiện tại của nhân vật ("LEFT" / "RIGHT")
        self.last_mob_dx = 0            # dx của quái cuối cùng nhìn thấy (px)
        self.last_mob_time = 0.0
        self.ghost_streak = 0           # số lần liên tiếp phải đoán quái đang sát người (trong vùng pet)
        self.last_chase_time = 0.0
        self.locked_target = None       # quái đang khóa mục tiêu: chỉ đổi mục tiêu khi quái này biến mất (đã hạ)
        self.kills = 0
        self.last_attack_time = 0.0
        self.retreating = False
        self.retreat_count = 0
        self.retreat_block_until = 0.0
        self.cmd_mark = (0, time.time())
        self.minimap_room = None
        self.rope_tries = 0
        self.last_rope_log = 0.0
        self.screen_ropes = []
        self.climb = None               # trạng thái leo dây (máy trạng thái)
        self.climb_fail_streak = 0
        self.last_gap_jump = 0.0
        self.climb_cooldown_until = 0.0
        self.exit_side_by_rope = {}
        self.dead_ropes = []            # [(x_pct_minimap, hết_hạn)] dây dẫn tới ngõ cụt (bục nhỏ không có quái / không dây tiếp)
        self.last_grab_x = None
        self.last_t4_rope_x = None
        self.t4_sides_done = set()
        self.t2_left_done = False
        self.t2_right_climbed = False
        self.floor_min_x = 100.0
        self.floor_max_x = 0.0
        self.exit_side_pref = "LEFT"      # phía nhảy khỏi dây lên bục (tự học: đổi khi thất bại)
        self.explore_dir = "LEFT"
        self.mob_blacklist = []         # [(dx, dy, hết_hạn)] mục tiêu "bất tử" (đánh mãi không chết) bị bỏ qua
        self.pos_ref = (0.0, 0.0)
        self.pos_still_since = time.time()
        self.last_retreat_dist = 0
        self.ground_y = None
        self.player_y_hist = []
        self.last_move_time = 0.0
        self.last_step_start = 0.0
        self.last_step_end = 0.0
        self.in_auto_step = False
        self.last_retreat_time = 0.0
        self.last_retreat_stuck_dir = None
        self.last_retreat_stuck_time = 0.0
        self.retreat_extra = 0.0
        self.last_retreat_log = 0.0
        self.mob_templates: list[dict] = []
        self.preview_snapshot = None
        self.templates_dir = os.path.join(os.path.dirname(os.path.abspath(config_path)), "mob_templates")
        self.reload_templates()
        if not self.mob_templates:
            try:
                self.restore_cloud_backup()
            except Exception:
                pass
        self.last_live_frame_time = 0.0   # lần cuối nhận được hình game TRỰC TIẾP (không tính ảnh mẫu)
        self.start_delay_until = 0.0      # thời điểm bắt đầu gửi phím (chừa vài giây để anh click vào cửa sổ game)
        self.last_nolive_warn = 0.0
        self.last_bitblt_retry = 0.0
        self.red_dots: list[tuple[float, float]] = []
        self.screen_monsters: list[dict] = []
        self.stranger_count = 0
        self.last_buff_time = 0.0
        self.next_micro_afk_time = time.time() + random.uniform(600, 1100)
        self.last_alarm_time = 0.0
        self.captcha_detected = False
        self.captcha_hits = 0
        self.captcha_clear_hits = 0
        self.captcha_beep_active = False
        self.logs: list[dict] = []
        self.latest_frame_bgr: np.ndarray | None = None
        self.last_browser_frame_time = 0.0
        self.bitblt_blocked = False
        self.frame_lock = threading.Lock()

        # CỔNG AN TOÀN: khi bấm DỪNG, mọi lệnh phím còn lại của bước đang chạy bị chặn ngay (chỉ cho phép nhả phím)
        _orig_send = self.hw.send_raw

        def _gated_send(cmd: str, _o=_orig_send):
            if self.in_auto_step and not self.running and not cmd.startswith(("RELALL", "KU:")):
                return "SKIP:STOPPED"
            if cmd in ("KD:LEFT", "KD:RIGHT"):
                self.facing_dir = cmd.split(":")[1]
            return _o(cmd)

        self.hw.send_raw = _gated_send
        self.last_can_do_cao_time = 0.0
        self._focus_game_window()
        self.add_log("INFO", f"✅ Khởi động thành công! Trạng thái mạch: {self.hw.device_info}")
        self._load_initial_sample_frame()

        self.vision_thread = threading.Thread(target=self._vision_loop, daemon=True)
        self.vision_thread.start()
        self.hotkey_thread = threading.Thread(target=self._hotkey_loop, daemon=True)
        self.hotkey_thread.start()
        self.worker_thread = threading.Thread(target=self._main_loop, daemon=True)
        self.worker_thread.start()

    def _load_initial_sample_frame(self):
        """Nạp sẵn ảnh thực tế 죽은나무의숲4 để hiển thị trực quan cấu hình bục đứng, dây leo & khóa mục tiêu."""
        if os.path.exists(SAMPLE_SCREENSHOT_PATH):
            try:
                img = cv2.imread(SAMPLE_SCREENSHOT_PATH)
                if img is not None:
                    norm = self.normalize_frame(img)
                    with self.frame_lock:
                        self.latest_frame_bgr = norm
                    self._process_vision_on_frame(norm)
                    self.add_log(
                        "INFO",
                        "🗺️ Đã nạp ảnh mẫu Map và cấu hình bục/dây leo chuẩn!",
                    )
            except Exception:
                pass

    # ------------------------------------------------------------------ config
    def load_config(self) -> dict:
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in data.items():
                    if k not in merged:
                        continue
                    if isinstance(v, dict) and isinstance(merged[k], dict):
                        for sk, sv in v.items():
                            merged[k][sk] = sv
                    else:
                        merged[k] = v
            except Exception:
                pass

        # Đảm bảo các hồ sơ map chuẩn luôn đồng bộ bục, dây leo & good_ropes mới nhất từ MAP_PRESETS
        profs = merged.setdefault("map_profiles", {})
        for mid, preset in MAP_PRESETS.items():
            profs[mid] = json.loads(json.dumps(preset))
        if merged.get("active_map") not in profs:
            merged["active_map"] = "ham_mo_3"
        act = profs[merged["active_map"]]
        if act.get("minimap_roi"):
            merged["minimap_roi"] = dict(act["minimap_roi"])
        return merged

    def _write_config(self):
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def save_config(self, new_cfg: dict) -> dict:
        for k, v in new_cfg.items():
            if k not in self.config:
                continue
            if isinstance(v, dict) and isinstance(self.config[k], dict):
                for sk, sv in v.items():
                    self.config[k][sk] = sv
            else:
                self.config[k] = v
        self._write_config()
        return self.config

    def add_log(self, level: str, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.logs.insert(0, {"time": ts, "level": level, "msg": msg})
        if len(self.logs) > 80:
            self.logs.pop()

    # -------------------------------------------------------------- resolution
    def get_resolution(self) -> tuple[int, int]:
        return RESOLUTION_PRESETS.get(self.config.get("resolution", "1280x720"), (REF_WIDTH, REF_HEIGHT))

    def set_resolution(self, res_key: str) -> bool:
        if res_key not in RESOLUTION_PRESETS:
            return False
        self.config["resolution"] = res_key
        self._write_config()
        w, h = RESOLUTION_PRESETS[res_key]
        self.add_log("INFO", f"📐 Đã kích hoạt độ phân giải {w}x{h} (ROI & Khoảng cách tự co giãn)")
        return True

    def normalize_frame(self, frame: np.ndarray) -> np.ndarray:
        """
        Chuẩn hóa MỌI khung hình từ bất kỳ độ phân giải màn hình / kích thước cửa sổ nào (1024x576, 1280x720,
        1366x768, 1600x900, 1920x1080, 2560x1440, 4K...) về chuẩn tham chiếu nội bộ 1280x720 (REF_WIDTH x REF_HEIGHT)
        để toàn bộ tọa độ Minimap, Dây Leo, Bục Đứng và Nhận Diện Quái khớp tuyệt đối 100% trên mọi máy!
        """
        tw, th = REF_WIDTH, REF_HEIGHT
        h_img, w_img = frame.shape[:2]
        if not getattr(self, "detected_monitor_res", ""):
            try:
                u = ctypes.windll.user32
                mw, mh = int(u.GetSystemMetrics(0)), int(u.GetSystemMetrics(1))
                if mw > 0 and mh > 0:
                    self.detected_monitor_res = f"{mw}x{mh}"
            except Exception:
                pass
        if not getattr(self, "detected_game_res", "") and w_img >= 640 and h_img >= 360:
            self.detected_game_res = f"{w_img}x{h_img}"
        if (w_img, h_img) == (tw, th):
            return frame
        interp = cv2.INTER_AREA if w_img > tw else cv2.INTER_LINEAR
        return cv2.resize(frame, (tw, th), interpolation=interp)

    def scaled_roi(self, key: str) -> dict:
        """
        Tự động khóa 4 cạnh khung trắng MINI MAP ở 폐광3 trên khung chuẩn 1280x720 (bất chấp Fullscreen hay Windowed,
        bất chấp độ dày thanh tiêu đề Windows 10/11 hay tỷ lệ DPI 100%/125%/150% trên máy khác).
        """
        r = dict(self.config[key])
        if key == "minimap_roi" and self.config.get("active_map") == "ham_mo_3":
            frame = getattr(self, "latest_frame_bgr", None)
            if frame is not None and frame.shape[0] >= 220 and frame.shape[1] >= 200:
                try:
                    sub = frame[10:240, 0:180]
                    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
                    white_mask = (hsv[:, :, 2] > 195) & (hsv[:, :, 1] < 45)
                    dark_mask = (hsv[:, :, 2] >= 35) & (hsv[:, :, 2] <= 115)
                    row_white = white_mask[:, 15:115].sum(axis=1)
                    row_dark = dark_mask[:, 15:115].sum(axis=1)
                    runs = []
                    cur_s = None
                    for idx, cnt in enumerate(row_dark):
                        if int(cnt) >= 60:
                            if cur_s is None:
                                cur_s = idx
                        else:
                            if cur_s is not None:
                                runs.append((cur_s, idx - 1))
                                cur_s = None
                    if cur_s is not None:
                        runs.append((cur_s, len(row_dark) - 1))
                    for s_idx, e_idx in runs:
                        span = e_idx - s_idx + 1
                        if 88 <= span <= 108:
                            has_top_w = any(int(row_white[max(0, s_idx - k)]) >= 70 for k in range(1, 5))
                            has_bot_w = any(int(row_white[min(len(row_white) - 1, e_idx + k)]) >= 70 for k in range(1, 5))
                            if has_top_w and has_bot_w:
                                y_dark_top = 10 + s_idx
                                r["y"] = y_dark_top - 10
                                r["h"] = 107
                                break
                    y0 = max(10, r["y"] + 10)
                    y1 = min(235, r["y"] + r["h"] - 2)
                    col_white = white_mask[y0 - 10 : y1 - 10, 120:155].sum(axis=0)
                    hits = [120 + i for i, cnt in enumerate(col_white) if int(cnt) >= 70]
                    if hits:
                        x_inner = hits[0]
                        r["w"] = 124 if x_inner <= 134 else (x_inner - 7)
                except Exception:
                    pass
        return {
            "x": int(round(r["x"])),
            "y": int(round(r["y"])),
            "w": int(round(r["w"])),
            "h": int(round(r["h"])),
        }

    # ----------------------------------------------------------------- capture
    def _is_game_window_title(self, title: str) -> bool:
        if not title:
            return False
        t_low = title.lower()
        custom = str(self.config.get("game_window_title", "")).strip().lower()
        if custom and custom in t_low:
            return True
        keywords = ("maple", "메이플", "planet", "story", "nexon")
        if not any(k in t_low for k in keywords):
            return False
        bad = ("chrome", "edge", "brave", "firefox", "opera", "ai auto", "radar", "antigravity", "visual studio", "powershell", "cmd.exe", "code")
        return not any(b in t_low for b in bad)

    def _find_game_hwnd(self) -> tuple[int | None, bool]:
        """Tìm HWND của cửa sổ game MapleStory (64-bit safe) và kiểm tra xem cửa sổ có đang ở tiền cảnh hay không."""
        try:
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            u.GetForegroundWindow.restype = wt.HWND
            u.IsWindowVisible.argtypes = [wt.HWND]
            u.IsWindowVisible.restype = wt.BOOL
            u.IsIconic.argtypes = [wt.HWND]
            u.IsIconic.restype = wt.BOOL
            u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
            u.GetWindowTextW.restype = ctypes.c_int

            fg = u.GetForegroundWindow()
            if fg and u.IsWindowVisible(fg) and not u.IsIconic(fg):
                b0 = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(fg, b0, 256)
                if self._is_game_window_title(b0.value):
                    self.cached_game_hwnd = int(fg)
                    return int(fg), True

            cached = getattr(self, "cached_game_hwnd", None)
            if cached and u.IsWindowVisible(cached) and not u.IsIconic(cached):
                bc = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(cached, bc, 256)
                if self._is_game_window_title(bc.value):
                    return int(cached), (int(cached) == int(fg or 0))

            found = []
            WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

            def _cb(hwnd, _):
                if hwnd and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd):
                    buf = ctypes.create_unicode_buffer(256)
                    u.GetWindowTextW(hwnd, buf, 256)
                    if self._is_game_window_title(buf.value):
                        found.append(int(hwnd))
                return True

            cb_func = WNDENUMPROC(_cb)
            u.EnumWindows(cb_func, 0)
            if found:
                self.cached_game_hwnd = found[0]
                return found[0], (found[0] == int(fg or 0))
        except Exception:
            pass
        return None, False

    def _get_game_window_rect(self) -> dict | None:
        """Lấy khung cửa sổ thực tế (DWM Extended Frame Bounds) của MapleStory trên Windows."""
        try:
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            dwm = ctypes.windll.dwmapi
            target_hwnd, is_fg = self._find_game_hwnd()
            if not target_hwnd:
                return None
            rect = wt.RECT()
            res = dwm.DwmGetWindowAttribute(
                wt.HWND(target_hwnd),
                ctypes.c_uint(9),  # DWMWA_EXTENDED_FRAME_BOUNDS
                ctypes.byref(rect),
                ctypes.sizeof(rect),
            )
            if res != 0:
                u.GetWindowRect(wt.HWND(target_hwnd), ctypes.byref(rect))
            w = int(rect.right - rect.left)
            h = int(rect.bottom - rect.top)
            if w >= 640 and h >= 400:
                return {"left": int(rect.left), "top": int(rect.top), "width": w, "height": h}
        except Exception:
            pass
        return None

    def _capture_game_window_bg(self) -> np.ndarray | None:
        """
        Chụp trực tiếp bề mặt DWM/DirectX của cửa sổ MapleStory bằng PrintWindow(PW_RENDERFULLCONTENT=2)
        với 64-bit ctypes handles chuẩn xác, hoạt động mượt 45-60 FPS ngay cả khi Chrome đè lên cửa sổ game!
        """
        try:
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            g = ctypes.windll.gdi32

            hwnd_int, _ = self._find_game_hwnd()
            if not hwnd_int:
                return None
            hwnd = wt.HWND(hwnd_int)

            u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
            u.GetWindowRect.restype = wt.BOOL
            u.GetWindowDC.argtypes = [wt.HWND]
            u.GetWindowDC.restype = wt.HDC
            u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
            u.ReleaseDC.restype = ctypes.c_int
            u.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
            u.PrintWindow.restype = wt.BOOL

            g.CreateCompatibleDC.argtypes = [wt.HDC]
            g.CreateCompatibleDC.restype = wt.HDC
            g.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
            g.CreateCompatibleBitmap.restype = wt.HBITMAP
            g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
            g.SelectObject.restype = wt.HGDIOBJ
            g.DeleteObject.argtypes = [wt.HGDIOBJ]
            g.DeleteObject.restype = wt.BOOL
            g.DeleteDC.argtypes = [wt.HDC]
            g.DeleteDC.restype = wt.BOOL
            g.GetDIBits.argtypes = [
                wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT,
                ctypes.c_void_p, ctypes.c_void_p, wt.UINT
            ]
            g.GetDIBits.restype = ctypes.c_int

            rect = wt.RECT()
            if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
                return None
            w = int(rect.right - rect.left)
            h = int(rect.bottom - rect.top)
            if w < 640 or h < 400:
                return None

            hdc_win = u.GetWindowDC(hwnd)
            if not hdc_win:
                return None
            hdc_mem = g.CreateCompatibleDC(hdc_win)
            if not hdc_mem:
                u.ReleaseDC(hwnd, hdc_win)
                return None
            hbmp = g.CreateCompatibleBitmap(hdc_win, w, h)
            if not hbmp:
                g.DeleteDC(hdc_mem)
                u.ReleaseDC(hwnd, hdc_win)
                return None

            old_obj = g.SelectObject(hdc_mem, hbmp)
            ok = u.PrintWindow(hwnd, hdc_mem, 2)  # PW_RENDERFULLCONTENT = 2 (DWM DirectX surface)
            if not ok:
                ok = u.PrintWindow(hwnd, hdc_mem, 0)
            frame = None
            if ok:
                class BITMAPINFOHEADER(ctypes.Structure):
                    _fields_ = [
                        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
                    ]
                bi = BITMAPINFOHEADER()
                bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bi.biWidth = w
                bi.biHeight = -h
                bi.biPlanes = 1
                bi.biBitCount = 32
                buf = ctypes.create_string_buffer(w * h * 4)
                lines_copied = g.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bi), 0)
                if lines_copied > 0:
                    arr = np.frombuffer(buf, dtype=np.uint8).reshape((h, w, 4))
                    bgr = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)
                    # Chuẩn hóa vùng Client Area (loại bỏ sai lệch thanh tiêu đề giữa Fullscreen / Windowed / 1080p / 2K / DPI 125%-150%)
                    mapped_client = False
                    try:
                        mon_w = int(u.GetSystemMetrics(0))
                        mon_h = int(u.GetSystemMetrics(1))
                        if mon_w > 0 and mon_h > 0:
                            self.detected_monitor_res = f"{mon_w}x{mon_h}"
                        u.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
                        u.GetClientRect.restype = wt.BOOL
                        u.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
                        u.ClientToScreen.restype = wt.BOOL
                        crect = wt.RECT()
                        pt = wt.POINT(0, 0)
                        if u.GetClientRect(hwnd, ctypes.byref(crect)) and u.ClientToScreen(hwnd, ctypes.byref(pt)):
                            dx0 = int(pt.x - rect.left)
                            dy0 = int(pt.y - rect.top)
                            cw = int(crect.right - crect.left)
                            ch = int(crect.bottom - crect.top)
                            if cw >= 640 and ch >= 360 and 0 <= dx0 < 40 and 0 <= dy0 < 95 and (dx0 + cw) <= w and (dy0 + ch) <= h:
                                cli = bgr[dy0 : dy0 + ch, dx0 : dx0 + cw]
                                if cli.size and float(cli.mean()) > 5.0:
                                    # Tự động cắt bỏ dải đen Letterbox/Pillarbox nếu màn hình máy mới là 16:10, 4:3 hoặc 21:9 Ultrawide
                                    row_m = cli.mean(axis=(1, 2))
                                    col_m = cli.mean(axis=(0, 2))
                                    nz_r = np.where(row_m > 3.5)[0]
                                    nz_c = np.where(col_m > 3.5)[0]
                                    if len(nz_r) >= int(ch * 0.72) and len(nz_c) >= int(cw * 0.72):
                                        cli = cli[int(nz_r[0]) : int(nz_r[-1]) + 1, int(nz_c[0]) : int(nz_c[-1]) + 1]
                                    new_game_res = f"{cw}x{ch}"
                                    if getattr(self, "detected_game_res", "") != new_game_res:
                                        self.detected_game_res = new_game_res
                                        m_lbl = getattr(self, "detected_monitor_res", "AUTO")
                                        self.add_log("INFO", f"📐 Tự động nhận diện & tích hợp độ phân giải máy: Màn hình {m_lbl} | Cửa sổ Game {new_game_res} -> Chuẩn hóa 1280x720!")
                                    interp = cv2.INTER_AREA if cli.shape[1] > REF_WIDTH else cv2.INTER_LINEAR
                                    cli_norm = cv2.resize(cli, (REF_WIDTH, REF_HEIGHT - 22), interpolation=interp)
                                    canon = np.zeros((REF_HEIGHT, REF_WIDTH, 3), dtype=np.uint8)
                                    if dy0 >= 6:
                                        top_bar = bgr[:dy0, dx0 : dx0 + cw]
                                        if top_bar.size:
                                            canon[:22] = cv2.resize(top_bar, (REF_WIDTH, 22), interpolation=cv2.INTER_LINEAR)
                                    canon[22:] = cli_norm
                                    bgr = canon
                                    mapped_client = True
                    except Exception:
                        pass
                    if not mapped_client and w > 20 and h > 20:
                        bgr = bgr[: h - 7, 7 : w - 7]
                    if bgr.size and float(bgr.mean()) > 5.0:
                        frame = bgr
            g.SelectObject(hdc_mem, old_obj)
            g.DeleteObject(hbmp)
            g.DeleteDC(hdc_mem)
            u.ReleaseDC(hwnd, hdc_win)
            return frame
        except Exception:
            return None

    def ingest_browser_frame_bytes(self, raw_bytes: bytes) -> bool:
        try:
            if not raw_bytes:
                return False
            now = time.time()
            if getattr(self, "last_direct_frame_time", 0.0) > now - 0.15:
                self.last_browser_frame_time = now
                return True
            arr = np.frombuffer(raw_bytes, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is None or not frame.size or float(frame.mean()) < 3.0:
                return False
            self.last_browser_frame_time = now
            frame = self.normalize_frame(frame)
            with self.frame_lock:
                self.latest_frame_bgr = frame
                self.last_live_frame_time = now
                self._pending_browser_frame = frame
            return True
        except Exception:
            return False

    def ingest_browser_frame(self, b64_jpeg: str) -> bool:
        try:
            if not b64_jpeg:
                return False
            if "," in b64_jpeg:
                b64_jpeg = b64_jpeg.split(",", 1)[1]
            return self.ingest_browser_frame_bytes(base64.b64decode(b64_jpeg))
        except Exception:
            return False

    def grab_frame(self) -> np.ndarray | None:
        try:
            if self.config.get("capture_mode") == "CAPTURE_CARD":
                idx = int(self.config.get("capture_card_index", 0))
                cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                tw, th = self.get_resolution()
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, tw)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, th)
                ret, frame = cap.read()
                cap.release()
                if ret and frame is not None:
                    self.bitblt_blocked = False
                    self.last_live_frame_time = time.time()
                    return self.normalize_frame(frame)

            # Ưu tiên 1: Chụp trực tiếp bề mặt DWM của cửa sổ MapleStory bằng PrintWindow(PW_RENDERFULLCONTENT=2)
            bg_frame = self._capture_game_window_bg()
            if bg_frame is not None and bg_frame.size and float(bg_frame.mean()) > 5.0:
                now = time.time()
                self.last_direct_frame_time = now
                self.last_live_frame_time = now
                return self.normalize_frame(bg_frame)

            # Ưu tiên 2: Chụp trực tiếp tọa độ cửa sổ game bằng mss (DirectX / Vsync tương thích cao)
            win_rect = self._get_game_window_rect()
            if win_rect is not None:
                with mss.mss() as sct:
                    raw = np.array(sct.grab(win_rect))
                    frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
                    if frame.size and float(frame.mean()) > 5.0:
                        now = time.time()
                        self.last_direct_frame_time = now
                        self.last_live_frame_time = now
                        return self.normalize_frame(frame)

            # Ưu tiên 3: Nếu không tìm thấy cửa sổ game riêng lẻ, chụp trực tiếp màn hình chính (Primary Monitor)
            with mss.mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                raw = np.array(sct.grab(mon))
                frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
                if frame.size and float(frame.mean()) > 5.0:
                    now = time.time()
                    self.last_direct_frame_time = now
                    self.last_live_frame_time = now
                    return self.normalize_frame(frame)
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------ vision
    def _process_vision_on_frame(self, frame: np.ndarray):
        self.analyze_minimap(frame)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        self.player_screen = mp.detect_screen_player(frame, self.player_pos, hsv=hsv)
        prof = self.get_active_profile()
        act = self.config.get("active_map")
        rules = MAP_PRESETS[act]["color_rules"] if act in MAP_PRESETS else prof.get("color_rules", [])
        self.screen_monsters = mp.detect_screen_monsters(
            frame, self.player_screen, templates=self.mob_templates, color_rules=tuple(rules), hsv=hsv
        )

        now_r = time.time()
        if now_r - getattr(self, "_last_rope_scan_time", 0.0) >= 0.45:
            self._last_rope_scan_time = now_r
            try:
                self.screen_ropes = (
                    mp.detect_screen_ropes(frame, self.player_screen, hsv=hsv)
                    if self.player_screen.get("detected")
                    else []
                )
            except Exception:
                self.screen_ropes = []

        # Mốc "mặt đất" của nhân vật = y thấp nhất trong 1.6s gần nhất, để lúc nhân vật đang NHẢY quái vẫn tính là cùng tầng
        tnow = time.time()
        if self.player_screen.get("detected"):
            self.player_y_hist.append((tnow, self.player_screen["y"]))
            self.player_y_hist = [(t_, y_) for (t_, y_) in self.player_y_hist if tnow - t_ <= 1.6]
            self.ground_y = max(y_ for (_, y_) in self.player_y_hist)
        if self.player_pos.get("detected") and not self.climb:
            px_cur = self.player_pos["x_pct"]
            self.floor_min_x = min(getattr(self, "floor_min_x", px_cur), px_cur)
            self.floor_max_x = max(getattr(self, "floor_max_x", px_cur), px_cur)
        if self.ground_y is not None:
            mm_det = bool(self.player_pos.get("detected"))
            px_cur = self.player_pos.get("x_pct", 50.0)
            py_cur = self.player_pos.get("y_pct", 50.0)
            fl_now = self._floor_of_y(py_cur, px_cur) if mm_det else 0
            is_hm3 = self.config.get("active_map") == "ham_mo_3"
            for m_ in self.screen_monsters:
                m_["dy"] = m_["cy"] - self.ground_y
                is_fly = str(m_.get("type", "")).startswith("FLY")
                if is_hm3 and mm_det:
                    mob_x_pct = px_cur + (m_["dx"] / 15.0)
                    if fl_now == 4:
                        in_plat_x = (mob_x_pct <= 41.5) if px_cur < 45.0 else (mob_x_pct >= 53.5)
                    elif fl_now == 3:
                        in_plat_x = 8.5 <= mob_x_pct <= 66.8
                    elif fl_now == 2:
                        in_plat_x = (mob_x_pct <= 36.5) if px_cur < 38.0 else (mob_x_pct >= 41.0)
                    else:
                        in_plat_x = 3.0 <= mob_x_pct <= 96.5

                    if fl_now == 3:
                        slope_dy = max(-115.0, min(90.0, 0.27 * m_["dx"]))
                        dy_rel = m_["dy"] - slope_dy
                        if is_fly:
                            same_v = (-95 <= dy_rel <= 45) or (-92 <= m_["dy"] <= 45)
                        else:
                            same_v = (-62 <= dy_rel <= 42) or (abs(m_["dx"]) <= 150 and -45 <= m_["dy"] <= 42)
                    elif fl_now in (2, 4):
                        # T2 & T4 là mặt bục phẳng: Dơi bay (-108..+45px), còn Zombie cùng tầng chỉ ở (-48..+38px); loại bỏ Zombie tầng trên (-70..-95px)!
                        same_v = (-108 <= m_["dy"] <= 45) if is_fly else (-48 <= m_["dy"] <= 38)
                    else:
                        # T1 có bậc tam cấp nhẹ: Dơi (-108..+45px), Zombie cùng tầng (-56..+42px)
                        same_v = (-108 <= m_["dy"] <= 45) if is_fly else (-56 <= m_["dy"] <= 42)
                    m_["same_floor"] = bool(in_plat_x and same_v)
                else:
                    m_["same_floor"] = (-108 <= m_["dy"] <= 45) if is_fly else (-56 <= m_["dy"] <= 42)
            # Ưu tiên số 1: Con Dơi (FLY_EYE) cùng tầng trong tầm <=430px được xếp đầu danh sách để bắn hạ trước tiên!
            self.screen_monsters.sort(
                key=lambda m: (
                    not m["same_floor"],
                    0 if (m["dist_px"] < 112 and -48 <= m.get("dy", 0) <= 38) else (
                        1 if (str(m.get("type", "")).startswith("FLY") and m["dist_px"] <= 430) else 2
                    ),
                    m["dist_px"],
                )
            )

        if self.config["thresholds"].get("red_is_stranger", False) and self.stranger_count > 0:
            self.trigger_alarm(
                f"Phát hiện {self.stranger_count} chấm đỏ (Người lạ/GM) trên Minimap!", frame
            )
            if self.running and self.config["thresholds"].get("stranger_pause", True):
                if not self.paused_by_radar:
                    self.hw.release_all()
                    self.paused_by_radar = True
                    self.add_log("ALERT", "⏸️ Tự động tạm dừng đánh vì có người lạ trong Map!")
        elif self.paused_by_radar:
            self.paused_by_radar = False
            self.add_log("INFO", "✅ Hết cảnh báo -> Tiếp tục Auto Farm!")

        # Kiểm tra Captcha / Máy phát hiện nói dối (거짓말탐지기): bật bíp bíp liên tục cho tới khi giải xong
        try:
            is_cap = bool(self.running and mp.detect_captcha_popup(frame))
        except Exception:
            is_cap = False
        if is_cap:
            self.captcha_hits += 1
            self.captcha_clear_hits = 0
            if self.captcha_hits >= 5 and not self.captcha_detected:
                self.captcha_detected = True
                self.hw.release_all()
                self.add_log(
                    "ALERT",
                    "🚨 PHÁT HIỆN CAPTCHA! Đã bật tiếng BÍP BÍP cảnh báo liên tục và tạm dừng Auto cho đến khi giải xong Captcha!",
                )
                self._ensure_captcha_beep_thread()
                if self.config["telegram"].get("enabled"):
                    threading.Thread(
                        target=self._send_telegram_alert,
                        args=("Phát hiện Captcha trên màn hình!", frame.copy()),
                        daemon=True,
                    ).start()
        else:
            self.captcha_hits = 0
            if self.captcha_detected:
                self.captcha_clear_hits += 1
                if self.captcha_clear_hits >= 2:
                    self.captcha_detected = False
                    self.captcha_clear_hits = 0
                    self.add_log("INFO", "✅ Đã giải xong Captcha -> Ngưng tiếng bíp bíp và tiếp tục Auto Farm!")

    def analyze_minimap(self, frame: np.ndarray):
        roi = self.scaled_roi("minimap_roi")
        h_img, w_img = frame.shape[:2]
        x = max(0, min(w_img - 10, roi["x"]))
        y = max(0, min(h_img - 10, roi["y"]))
        w = max(10, min(w_img - x, roi["w"]))
        h = max(10, min(h_img - y, roi["h"]))

        crop = frame[y : y + h, x : x + w]
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        scale = self.get_resolution()[0] / REF_WIDTH

        # Nếu vùng minimap đang bị che bởi giao diện toàn màn hình (Chợ/Cash Shop/Login có nền sáng V > 140) -> không nhận nhầm chấm vàng
        if float(np.median(hsv[4:-4, 4:-4, 2])) > 140.0:
            self.player_pos["detected"] = False
            self.red_dots = []
            self.stranger_count = 0
            return

        # Chấm vàng = nhân vật của mình (H>=24 để loại tuyệt đối chấm cam cổng dịch chuyển H=20..22 trên Tầng 2)
        scroll_pct = mp.get_minimap_scroll_pct(crop) if self.config.get("active_map") == "ham_mo_3" else 0.0
        mask_yellow = cv2.inRange(hsv, np.array([24, 120, 165]), np.array([38, 255, 255]))
        mask_yellow[: int(h * 0.11), :] = 0  # loại bỏ vùng viền tiêu đề/nút WORLD phía trên khung tối minimap
        cnts_y, _ = cv2.findContours(mask_yellow, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        valid_y = [c for c in cnts_y if 2 <= cv2.boundingRect(c)[2] <= 12 and 2 <= cv2.boundingRect(c)[3] <= 12]
        raw_y_pct = 0.0
        if valid_y:
            best_c = max(valid_y, key=lambda c: cv2.boundingRect(c)[2] * cv2.boundingRect(c)[3])
            m_y = cv2.moments(best_c)
            if m_y["m00"] > 0:
                cx_y = m_y["m10"] / m_y["m00"]
                cy_y = m_y["m01"] / m_y["m00"]
            else:
                bx, by, bw, bh = cv2.boundingRect(best_c)
                cx_y, cy_y = bx + bw / 2.0, by + bh / 2.0
            raw_x_pct = round(float(cx_y) / w * 100.0, 1)
            raw_y_pct = round(float(cy_y) / h * 100.0, 1)
            norm_y_pct = round(max(2.0, raw_y_pct - scroll_pct), 1)
            now_mm = time.time()
            prev_det_t = getattr(self, "last_pos_det_time", 0.0)
            if (
                self.player_pos.get("detected")
                and (now_mm - prev_det_t) < 0.65
                and abs(norm_y_pct - self.player_pos["y_pct"]) > 22.0
            ):
                # Chấm vàng bị cổng dịch chuyển che khuất tạm thời -> giữ nguyên vị trí hợp lệ trước đó, chống nhảy tầng ảo
                raw_y_pct = self.player_pos.get("raw_y_pct", self.player_pos["y_pct"])
            else:
                self.last_pos_det_time = now_mm
                self.player_pos = {
                    "x_pct": raw_x_pct,
                    "y_pct": norm_y_pct,
                    "raw_y_pct": raw_y_pct,
                    "detected": True,
                }
        else:
            if time.time() - getattr(self, "last_pos_det_time", 0.0) >= 0.8:
                self.player_pos["detected"] = False
        if self.player_pos["detected"]:
            if abs(self.player_pos["x_pct"] - self.pos_ref[0]) > 0.7 or abs(self.player_pos["y_pct"] - self.pos_ref[1]) > 0.7:
                self.pos_ref = (self.player_pos["x_pct"], self.player_pos["y_pct"])
                self.pos_still_since = time.time()
        try:
            if self.player_pos["detected"]:
                prof = self.get_active_profile()
                lo, hi, plat = mp.get_safe_bounds(
                    prof, self.player_pos["x_pct"], self.player_pos["y_pct"], 5.0, 95.0
                )
                bound_l = round(max(0.0, self.player_pos["x_pct"] - lo), 1)
                bound_r = round(max(0.0, hi - self.player_pos["x_pct"]), 1)
                if plat is not None:
                    self.minimap_room = {"LEFT": bound_l, "RIGHT": bound_r}
                else:
                    raw_room = mp.scan_minimap_room(
                        crop, self.player_pos["x_pct"], raw_y_pct, self.player_pos["y_pct"]
                    )
                    self.minimap_room = {
                        "LEFT": min(raw_room.get("LEFT", bound_l), bound_l),
                        "RIGHT": min(raw_room.get("RIGHT", bound_r), bound_r),
                    }
        except Exception:
            pass

        # Chấm đỏ trên minimap
        mask_red = cv2.bitwise_or(
            cv2.inRange(hsv, np.array([0, 160, 160]), np.array([8, 255, 255])),
            cv2.inRange(hsv, np.array([170, 160, 160]), np.array([180, 255, 255])),
        )
        contours, _ = cv2.findContours(mask_red, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        min_a, max_a = 2 * scale * scale, 120 * scale * scale
        dots = []
        for c in contours:
            if min_a <= cv2.contourArea(c) <= max_a:
                m = cv2.moments(c)
                if m["m00"] > 0:
                    dots.append((round(m["m10"] / m["m00"] / w * 100.0, 1),
                                 round(m["m01"] / m["m00"] / h * 100.0, 1)))
        self.red_dots = dots
        self.stranger_count = len(dots)

    # ------------------------------------------------------------------- alarm
    def trigger_alarm(self, reason: str, frame: np.ndarray | None = None):
        now = time.time()
        if now - self.last_alarm_time < 6.0:
            return
        self.last_alarm_time = now
        self.add_log("ALERT", f"🚨 BÁO ĐỘNG RADAR: {reason}")

        if self.config["thresholds"].get("sound_alarm", True):
            threading.Thread(target=self._play_siren, daemon=True).start()

        if self.config["telegram"].get("enabled") and frame is not None:
            threading.Thread(
                target=self._send_telegram_alert, args=(reason, frame.copy()), daemon=True
            ).start()

    @staticmethod
    def _play_siren():
        try:
            for _ in range(3):
                winsound.Beep(1350, 220)
                winsound.Beep(950, 220)
        except Exception:
            pass

    def _ensure_captcha_beep_thread(self):
        if self.captcha_beep_active:
            return
        self.captcha_beep_active = True
        threading.Thread(target=self._captcha_beep_loop, daemon=True).start()

    def _captcha_beep_loop(self):
        """Phát tiếng BÍP BÍP liên tục khi phát hiện Captcha; tự động ngưng ngay khi giải xong Captcha."""
        try:
            while self.captcha_detected:
                if self.config["thresholds"].get("sound_alarm", True):
                    try:
                        winsound.Beep(1650, 180)
                        if not self.captcha_detected:
                            break
                        time.sleep(0.08)
                        winsound.Beep(1650, 180)
                    except Exception:
                        pass
                for _ in range(10):
                    if not self.captcha_detected:
                        break
                    time.sleep(0.05)
        finally:
            self.captcha_beep_active = False

    def _send_telegram_alert(self, reason: str, frame: np.ndarray):
        tg = self.config["telegram"]
        token = tg.get("bot_token", "").strip()
        chat_id = tg.get("chat_id", "").strip()
        if not token or not chat_id:
            return
        try:
            annotated = self.draw_captcha_grid_overlay(frame)
            ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not ok:
                return
            url = f"https://api.telegram.org/bot{token}/sendPhoto"
            caption = (
                f"🚨 [MAPLE PLANET RADAR ALERT]\n"
                f"• Lý do: {reason}\n"
                f"• Vị trí Minimap: X={self.player_pos['x_pct']}% | Y={self.player_pos['y_pct']}%"
            )
            files = {"photo": ("radar_alert.jpg", io.BytesIO(buf.tobytes()), "image/jpeg")}
            requests.post(url, data={"chat_id": chat_id, "caption": caption}, files=files, timeout=8)
        except Exception as e:
            self.add_log("WARN", f"Lỗi gửi Telegram: {e}")

    def draw_captcha_grid_overlay(self, frame: np.ndarray) -> np.ndarray:
        out = frame.copy()
        roi = self.scaled_roi("captcha_roi")
        x0, y0, w, h = roi["x"], roi["y"], roi["w"], roi["h"]
        rows, cols = 4, 4
        cell_w, cell_h = w // cols, h // rows
        row_labels = ["A", "B", "C", "D"]
        for r in range(rows):
            for c in range(cols):
                cx1, cy1 = x0 + c * cell_w, y0 + r * cell_h
                cv2.rectangle(out, (cx1, cy1), (cx1 + cell_w, cy1 + cell_h), (0, 255, 255), 1)
                cv2.putText(out, f"{row_labels[r]}{c+1}", (cx1 + 6, cy1 + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
        return out

    def click_captcha_grid_cell(self, cell_code: str) -> str:
        cell_code = cell_code.strip().upper()
        row_map = {"A": 0, "B": 1, "C": 2, "D": 3}
        if len(cell_code) != 2 or cell_code[0] not in row_map or not cell_code[1].isdigit():
            return "ERR:INVALID_CELL"
        r = row_map[cell_code[0]]
        c = int(cell_code[1]) - 1
        if not (0 <= c < 4):
            return "ERR:INVALID_COL"
        roi = self.scaled_roi("captcha_roi")
        cell_w, cell_h = roi["w"] // 4, roi["h"] // 4
        target_x = roi["x"] + c * cell_w + cell_w // 2
        target_y = roi["y"] + r * cell_h + cell_h // 2
        self.add_log("INFO", f"🖱️ Click Captcha Ô {cell_code} tại ({target_x}, {target_y})")
        return self.hw.click_at(target_x, target_y, button="L", jitter_px=5)

    def send_korean_quick_reply(self, reply_id: str) -> bool:
        item = next((x for x in KOREAN_QUICK_REPLIES if x["id"] == reply_id), None)
        if not item:
            return False
        kr_text = item["kr"]
        subprocess.run(["powershell", "-Command", f"Set-Clipboard -Value '{kr_text}'"], check=False)
        self.hw.release_all()
        time.sleep(0.12)
        self.hw.key_tap("ENTER", 60)
        time.sleep(random.uniform(0.18, 0.32))
        self.hw.key_down("CTRL")
        time.sleep(0.05)
        self.hw.key_tap("V", 55)
        time.sleep(0.05)
        self.hw.key_up("CTRL")
        time.sleep(random.uniform(0.20, 0.38))
        self.hw.key_tap("ENTER", 60)
        self.add_log("INFO", f"🗣️ Đã gửi câu trả lời tiếng Hàn: {kr_text} ({item['vi']})")
        return True

    # -------------------------------------------------------------------- auto
    # ------------------------------------------------------------- mob templates
    def _map_template_dir(self) -> str:
        d = os.path.join(self.templates_dir, str(self.config.get("active_map", "ham_mo_3")))
        os.makedirs(d, exist_ok=True)
        return d

    def reload_templates(self):
        self.mob_templates = []
        try:
            d = self._map_template_dir()
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".png"):
                    img = cv2.imdecode(np.fromfile(os.path.join(d, fn), dtype=np.uint8), cv2.IMREAD_COLOR)
                    if img is not None:
                        self.mob_templates.append({"name": os.path.splitext(fn)[0].split("_")[0], "gray": cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)})
        except Exception:
            pass

    def learn_mob(self, fx0: float, fy0: float, fx1: float, fy1: float, name: str = "mob") -> dict:
        """Lưu khung người dùng kéo trên preview làm mẫu quái (cắt từ đúng khung hình đang hiển thị)."""
        snap = self.preview_snapshot
        if snap is None:
            self.add_log("WARN", "Chưa có khung hình game để học quái!")
            return {"ok": False}
        fr = snap if snap.shape[1] == 1280 else cv2.resize(snap, (1280, 720))
        x0, x1 = sorted((int(fx0 * 1280), int(fx1 * 1280)))
        y0, y1 = sorted((int(fy0 * 720), int(fy1 * 720)))
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(1280, x1), min(720, y1)
        if x1 - x0 < 12 or y1 - y0 < 12:
            self.add_log("WARN", "Khung quá nhỏ - kéo khung ôm sát con quái (tối thiểu ~12px)!")
            return {"ok": False}
        crop = fr[y0:y1, x0:x1]
        safe = "".join(c for c in (name or "mob") if c.isalnum()).lower() or "mob"
        d = self._map_template_dir()
        fn = os.path.join(d, f"{safe}_{int(time.time())}.png")
        ok, buf = cv2.imencode(".png", crop)
        if ok:
            buf.tofile(fn)
        self.reload_templates()
        self.add_log("INFO", f"📸 Đã học quái [{safe}] {x1 - x0}x{y1 - y0}px (map có {len(self.mob_templates)} mẫu)")
        return {"ok": True, "templates": len(self.mob_templates)}

    def clear_templates(self) -> int:
        d = self._map_template_dir()
        n = 0
        for fn in os.listdir(d):
            if fn.lower().endswith(".png"):
                os.remove(os.path.join(d, fn))
                n += 1
        self.reload_templates()
        self.add_log("INFO", f"🧹 Đã xóa {n} mẫu quái của map này")
        return n

    def test_dash(self, direction: str = "RIGHT", delay: float = 3.0):
        """Test riêng ALT+E: sau `delay` giây (kịp click vào game) lướt 1 lần để kiểm tra phím có ăn trong game không."""
        def _run():
            self.add_log("INFO", f"🧪 Test ALT+E {direction} sau {delay:.0f}s - hãy click vào cửa sổ game!")
            time.sleep(delay)
            self.last_attack_time = 0.0
            self._dash(direction)
            self.add_log("INFO", "🧪 Đã gửi ALT+E (nếu nhân vật không nhảy/lướt: kiểm tra phím Jump/Lướt trong ô cấu hình)")
        threading.Thread(target=_run, daemon=True).start()

    def _wait_fresh_frame(self):
        """Chờ khung hình mới từ luồng Vision tốc độ cao (~55 FPS) mà không bao giờ gây trễ/khựng nhịp di chuyển."""
        deadline = time.time() + 0.025
        while self.running and time.time() < deadline and self.last_live_frame_time < self.last_step_end + 0.012:
            time.sleep(0.006)

    def has_live_frame(self) -> bool:
        return time.time() - self.last_live_frame_time < 3.0

    def _focus_game_window(self):
        try:
            u = ctypes.windll.user32
            fg = u.GetForegroundWindow()
            if fg:
                b0 = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(fg, b0, 256)
                if self._is_game_window_title(b0.value):
                    return
            target_hwnd, _ = self._find_game_hwnd()
            if target_hwnd:
                u.ShowWindow(target_hwnd, 9)
                u.BringWindowToTop(target_hwnd)
                u.SetForegroundWindow(target_hwnd)
        except Exception:
            pass

    def start_auto(self, source: str = "web"):
        if not self.hw.connected:
            self.hw.connect()
        self._focus_game_window()
        self.climb = None
        self.retreating = False
        self.retreat_count = 0
        self.locked_target = None
        self.last_mob_seen = time.time()
        self.tier_since = time.time()
        self.running = True
        self.paused_by_radar = False
        self.next_micro_afk_time = time.time() + random.uniform(540, 980)
        name = self.get_active_profile().get("name")
        if source == "hotkey":
            self.start_delay_until = time.time() + 0.3
            self.add_log("INFO", f"⌨️ PHÍM TẮT: ▶️ CHẠY Auto trên [{name}]")
        else:
            self.start_delay_until = time.time() + 2.0
            self.add_log(
                "INFO",
                f"▶️ Đã BẬT Auto trên [{name}]!",
            )
        if not self.has_live_frame():
            self.add_log("WARN", "⚠️ Đang tìm cửa sổ game MapleStory trên Windows...")

    def stop_auto(self, source: str = "web"):
        self.running = False
        self.hw.release_all()
        self.climb = None
        self.retreating = False
        self.retreat_count = 0
        self.locked_target = None
        tag = "⌨️ PHÍM TẮT: " if source == "hotkey" else ""
        self.add_log("INFO", f"{tag}⏹️ Đã DỪNG Auto và nhả toàn bộ phím phần cứng (RELALL)")

    def _wait_attack_end(self, extra: float = 0.0):
        """Chờ animation ném W kết thúc vừa đủ để bấm ALT nhảy ăn ngay không bị khựng."""
        anim = min(0.32, float(self.config["thresholds"].get("attack_anim_sec", 0.32)))
        wait = anim - (time.time() - self.last_attack_time) + extra
        if wait > 0:
            time.sleep(min(0.6, wait))

    def _spam_attack(self, count: int):
        key = self.config["keys"]["attack"]
        for _ in range(count):
            self.hw.key_tap(key, 42)
            self.last_attack_time = time.time()
            time.sleep(0.045)

    def _face_direction(self, direction: str):
        """Chạm cực ngắn (35ms) để nhân vật xoay mặt về hướng quái mà không bước tới sát quái."""
        self.hw.send_raw(f"KP:{direction.upper()}:35")
        time.sleep(0.03)

    def _throw_toward(self, direction: str, count: int):
        """
        Định vị hướng quái tuyệt đối & Xả W LIÊN TỤC KHÔNG NGẮT QUÃNG (~24 phát/giây) cho đến khi hạ gục hoàn toàn quái:
        - Ngay phát đầu tiên (`shot_idx == 0`) và định kỳ mỗi 6 phát (hoặc sau khi vừa đáp đất từ ALT+E):
          chốt cứng hướng mặt `direction` (`LEFT` / `RIGHT`) để nhân vật không bao giờ quay lưng ném W sai hướng.
        - Tự động theo dõi hướng quái thời gian thực ngay trong luồng xả W: nếu quái bước qua lưng hoặc chết và có quái phía sau,
          xoay mặt 180 độ ngay lập tức và tiếp tục xả W liền mạch.
        - Tự động đệm nhảy `ALT` (Jump-Throw) khi gặp quái bay cao hoặc đứng trên dốc cao (`dy < -42px`).
        - Nếu xả W liên tục >1.45s mà quái ở xa (>235px) trên dốc chưa chết: tự động nhích 1 bước ngắn (~55px) áp sát vào tâm tầm ngọt rồi xả W tiếp.
        """
        key = self.config["keys"]["attack"].upper()
        jump_k = self.config["keys"]["jump"].upper()
        direction = direction.upper()
        th = self.config["thresholds"]
        dash_mode = str(th.get("dash_mode", "TELEPORT")).upper()
        if dash_mode in ("TELEPORT", "AUTO"):
            dash_mode = "TELEPORT"

        if dash_mode == "TELEPORT":
            min_px = 0.0
            min_px_interrupt = 0.0
            max_px = float(th.get("max_attack_dist_px", 195))
            count = min(count, 3)
        else:
            min_px = max(120.0, float(th.get("min_attack_dist_px", 125)))
            min_px_interrupt = max(102.0, min_px - 16.0)
            max_px = min(375.0, max(280.0, float(th.get("max_attack_dist_px", 365))))

        # Nếu vừa lướt ALT+E xong còn đang đáp đất: giữ sẵn phím hướng về phía quái trong lúc chạm đất để xoay mặt ăn 100%
        since_move = time.time() - self.last_move_time
        if since_move < 0.23:
            self.hw.key_down(direction)
            time.sleep(max(0.035, min(0.14, 0.23 - since_move)))
            self.hw.key_up(direction)
            self.facing_dir = direction

        need_turn = True
        t_start = time.time()
        last_seen_in_dir = t_start
        last_jump_in_throw = 0.0
        last_micro_step = t_start
        shot_idx = 0

        while self.running and (time.time() - t_start) < 5.0 and shot_idx < max(1, count):
            now_pre = time.time()
            mobs_now = self.screen_monsters
            same_now = [m_ for m_ in mobs_now if m_.get("same_floor") and not m_.get("ghost")]

            # 1) Có quái cùng tầng tiến sát vào vùng nguy hiểm (< min_px_interrupt) và đang được phép lùi -> ngắt để ALT+E tìm khoảng trống ngay!
            can_retreat_now = (now_pre >= self.retreat_block_until) or (shot_idx >= 8)
            if can_retreat_now and any(m_["dist_px"] < min_px_interrupt and -52 <= m_.get("dy", 0) <= 42 for m_ in same_now):
                break

            # 2) Định vị hướng quái thời gian thực ngay trong luồng xả W
            dir_mobs = [
                m_ for m_ in same_now
                if ((direction == "RIGHT" and m_["dx"] >= -10) or (direction == "LEFT" and m_["dx"] <= 10))
                and m_["dist_px"] <= max_px + 25
            ]
            opp_dir = "LEFT" if direction == "RIGHT" else "RIGHT"
            opp_mobs = [
                m_ for m_ in same_now
                if ((opp_dir == "RIGHT" and m_["dx"] >= 10) or (opp_dir == "LEFT" and m_["dx"] <= -10))
                and m_["dist_px"] <= max_px + 25
            ]
            if shot_idx > 0:
                dir_flies = [m_ for m_ in dir_mobs if str(m_.get("type", "")).startswith("FLY")]
                opp_flies = [m_ for m_ in opp_mobs if str(m_.get("type", "")).startswith("FLY")]
                if not dir_mobs and opp_mobs and (now_pre - last_seen_in_dir) >= 0.06:
                    direction = opp_dir
                    need_turn = True
                    dir_mobs = opp_mobs
                    last_seen_in_dir = now_pre
                    last_micro_step = now_pre
                elif opp_flies and not dir_flies and (not dir_mobs or dir_mobs[0]["dist_px"] >= 115):
                    # Phát hiện Con Dơi (FLY) ở hướng ngược lại trong khi hướng đang bắn chỉ có Zombie -> quay sang bắn Dơi trước tiên!
                    direction = opp_dir
                    need_turn = True
                    dir_mobs = opp_mobs
                    last_seen_in_dir = now_pre
                    last_micro_step = now_pre
                elif dir_mobs and opp_mobs and opp_mobs[0]["dist_px"] + 55 < dir_mobs[0]["dist_px"] and opp_mobs[0]["dist_px"] < 210:
                    direction = opp_dir
                    need_turn = True
                    dir_mobs = opp_mobs
                    last_seen_in_dir = now_pre
                    last_micro_step = now_pre

            # 3) Nếu không phải Mage Teleport: ưu tiên bắn Dơi bay cao hoặc quái đứng trên bậc cao (đệm nhảy ALT)
            dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
            has_high_fly = any(
                str(m_.get("type", "")).startswith("FLY") and m_.get("dy", 0) < -26 and m_["dist_px"] <= max_px + 25
                for m_ in dir_mobs
            )
            all_high_mobs = bool(dir_mobs) and all(m_.get("dy", 0) < -38 for m_ in dir_mobs)
            if dash_mode != "TELEPORT" and (has_high_fly or all_high_mobs) and (now_pre - last_jump_in_throw) >= 0.42:
                self.hw.key_down(direction)
                time.sleep(0.032)
                self.hw.send_raw(f"KP:{jump_k}:42")
                self.hw.key_up(direction)
                self.facing_dir = direction
                self.last_throw_dir = direction
                need_turn = False
                last_jump_in_throw = time.time()
                time.sleep(0.042)

            # 4) Chốt hướng mặt tuyệt đối (khi mới vào luồng, khi đổi hướng, ở phát thứ 2 sau đáp đất, hoặc định kỳ mỗi 6 phát) + Xả xung W tốc độ cao
            reassert_dir = (shot_idx in (0, 2)) or (shot_idx % 6 == 0)
            if need_turn or self.facing_dir != direction:
                self.hw.key_down(direction)
                rem_turn = 0.22 - (time.time() - self.last_attack_time)
                time.sleep(max(0.042, min(0.22, rem_turn + 0.030)) if rem_turn > 0 else 0.042)
                self.hw.send_raw(key)
                self.hw.key_up(direction)
                self.facing_dir = direction
                self.last_throw_dir = direction
                need_turn = False
            elif reassert_dir:
                self.hw.key_down(direction)
                time.sleep(0.032)
                self.hw.send_raw(key)
                self.hw.key_up(direction)
                self.facing_dir = direction
                self.last_throw_dir = direction
            else:
                self.hw.send_raw(key)
                self.last_throw_dir = direction

            shot_idx += 1
            now_t = time.time()
            self.last_attack_time = now_t
            self.current_playbook = f"XA_W_LIEN_TUC_{direction}"
            time.sleep(max(0.12, float(th.get("attack_anim_sec", 0.32))))

            mobs_after = self.screen_monsters
            same_after = [m_ for m_ in mobs_after if m_.get("same_floor") and not m_.get("ghost")]
            if can_retreat_now and any(m_["dist_px"] < min_px_interrupt and -52 <= m_.get("dy", 0) <= 42 for m_ in same_after):
                break
            dir_mobs_after = [
                m_ for m_ in same_after
                if ((direction == "RIGHT" and m_["dx"] >= -12) or (direction == "LEFT" and m_["dx"] <= 12))
                and m_["dist_px"] <= max_px + 20
            ]
            if dir_mobs_after:
                last_seen_in_dir = now_t
                # Nếu đã xả W liên tục >=1.45s mà quái trên dốc vẫn còn ở cự ly >230px: nhích nhẹ 1 bước (~55px) vào tâm tầm ngọt hoặc đệm nhảy vượt bậc dốc
                if (now_t - last_micro_step) >= 1.45:
                    last_micro_step = now_t
                    closest_d = min(m_["dist_px"] for m_ in dir_mobs_after)
                    room_d = (self.minimap_room or {}).get(direction, 99.0)
                    if closest_d > 230 and room_d > 4.5:
                        self.hw.key_down(direction)
                        time.sleep(0.16)
                        self.hw.key_up(direction)
                        self.last_move_time = time.time()
                        self.facing_dir = direction
                    elif dash_mode != "TELEPORT" and any(abs(m_.get("dy", 0)) >= 22 for m_ in dir_mobs_after) and (now_t - last_jump_in_throw) >= 0.48:
                        self.hw.send_raw(f"KP:{jump_k}:42")
                        last_jump_in_throw = time.time()
            else:
                far_in_dir = [
                    m_ for m_ in same_after
                    if ((direction == "RIGHT" and m_["dx"] > 0) or (direction == "LEFT" and m_["dx"] < 0))
                    and m_["dist_px"] > max_px + 20
                ]
                if far_in_dir and (now_t - last_seen_in_dir) >= 0.14:
                    # Quái đã lùi ra ngoài tầm tiêu (>385px) -> ngắt ngay để lướt/bước tới áp sát vào tầm ngọt 280px rồi xả W tiếp
                    break
                if (now_t - last_seen_in_dir) >= 0.26 and (now_t - t_start) >= 0.18:
                    # Quái đã biến mất hoàn toàn >0.26s -> xác nhận đã hạ gục, chuyển mục tiêu hoặc lướt tiếp ngay!
                    break

    def _jump_throw_toward(self, direction: str):
        """
        Nhảy tại chỗ + phóng W liên hoàn trên không (Jump-Throw chuẩn Thích Khách):
        trị cả Dơi Mắt (플라이아이) bay cao lẫn Zombie đứng trên bậc/dốc cao (dy < -42px).
        """
        keys = self.config["keys"]
        direction = direction.upper()
        self._wait_attack_end()
        self.hw.key_down(direction)
        time.sleep(0.035)
        self.hw.key_tap(keys["jump"], 50)
        self.hw.key_up(direction)
        self.last_throw_dir = direction
        time.sleep(0.085)
        self.hw.key_tap(keys["attack"], 38)
        self.last_attack_time = time.time()
        time.sleep(0.068)
        self.hw.key_tap(keys["attack"], 38)
        self.last_attack_time = time.time()
        time.sleep(0.11)

    def _move_fast(self, direction: str, dist_px: float, walk_s: float | None = None, stop_on_mob: bool = False) -> bool:
        """Di chuyển: với Mage dùng Teleport (E), với Thief dùng Flash Jump (ALT+E)."""
        room = (self.minimap_room or {}).get(direction, 99.0)
        dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
        if dash_mode in ("TELEPORT", "AUTO"):
            if dist_px >= 110 and room >= 5.0:
                self._dash(direction, fast_retreat=True)
                return True
            return self._walk(
                direction,
                walk_s if walk_s else min(0.65, max(0.12, dist_px / 260.0)),
                stop_on_mob=stop_on_mob,
            )
        if dist_px >= 165 and room >= 11.5:
            self._dash(direction, fast_retreat=True)
            return True
        return self._walk(
            direction,
            walk_s if walk_s else min(0.48, max(0.035, dist_px / 340.0)),
            stop_on_mob=stop_on_mob,
        )

    def _travel(self, direction: str, dx_pct: float):
        """Di chuyển về hướng `direction`: còn đủ bục thì lướt/Teleport nhanh, sát mép thì đi bộ."""
        dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
        min_room = 5.0 if dash_mode in ("TELEPORT", "AUTO") else 11.5
        min_dx = 3.5 if dash_mode in ("TELEPORT", "AUTO") else 5.5
        if abs(dx_pct) > min_dx and (self.minimap_room or {}).get(direction, 99.0) >= min_room:
            self._dash(direction, fast_retreat=True)
            return
        self._walk(direction, min(0.70, 0.10 * abs(dx_pct) + 0.05))

    def _select_target(self, mobs: list, now: float):
        """
        Khóa mục tiêu siêu nhạy - ƯU TIÊN SỐ 1 BẮN HẠ CON DƠI (FLY_EYE) TRƯỚC TIÊN:
        - Nếu trên cùng tầng có Con Dơi (FLY) trong tầm <=430px (và không có Zombie nào đang đè sát người <112px),
          lập tức khóa và bắn hạ Con Dơi trước tiên (kể cả khi đang khóa dở 1 con Zombie)!
        - Khi quái đang đánh biến mất -> chuyển mục tiêu NGAY LẬP TỨC (0ms delay).
        """
        self.mob_blacklist = [b for b in self.mob_blacklist if b[2] > now]
        if self.mob_blacklist:
            mobs = [m_ for m_ in mobs
                    if not any(abs(m_["dx"] - b[0]) < 14 and abs(m_["dy"] - b[1]) < 14 for b in self.mob_blacklist)]
        same = [m_ for m_ in mobs if m_.get("same_floor") and m_["dist_px"] <= 680]
        fly_targets = [m_ for m_ in same if str(m_.get("type", "")).startswith("FLY") and m_["dist_px"] <= 430]
        close_danger = [m_ for m_ in same if m_["dist_px"] < 112 and -48 <= m_.get("dy", 0) <= 38]

        lock = self.locked_target
        moved_recently = now - self.last_move_time < 0.40
        if moved_recently:
            lock = None
            self.locked_target = None
        radius = 155
        if lock:
            is_fly_lock = str(lock.get("type", "")).startswith("FLY")
            # Nếu đang khóa Zombie mà xuất hiện Con Dơi (FLY) trong tầm <=430px (và không bị Zombie áp sát <112px) -> chuyển sang bắn Dơi ngay!
            if not is_fly_lock and fly_targets and not close_danger:
                pick = fly_targets[0]
                self.locked_target = {"cx": pick["cx"], "cy": pick["cy"], "dx": pick["dx"], "dy": pick["dy"],
                                      "type": pick.get("type", ""), "t": now,
                                      "born": now, "dx0": pick["dx"], "dy0": pick["dy"], "kills0": self.kills}
                return pick
            grace = 0.16 if is_fly_lock else 0.10
            best, best_d = None, 1e9
            for m_ in same:
                d = ((m_["cx"] - lock["cx"]) ** 2 + (m_["cy"] - lock["cy"]) ** 2) ** 0.5
                if d < best_d:
                    best, best_d = m_, d
            if same and (same[0]["dist_px"] < 125 or (best is not None and same[0]["dist_px"] < best["dist_px"] - 35)):
                best = same[0]
                best_d = 0.0
            if best is not None and best_d <= radius:
                born = lock.get("born", now)
                ref = lock.get("ref", (best["dx"], best["dy"], now))
                if abs(best["dx"] - ref[0]) >= 14 or abs(best["dy"] - ref[1]) >= 14:
                    ref = (best["dx"], best["dy"], now)
                if now - ref[2] > 9.0 and now - self.last_move_time > 9.0:
                    self.mob_blacklist.append((best["dx"], best["dy"], now + 60.0))
                    self.locked_target = None
                    self.add_log("WARN", f"⚠️ Mục tiêu đứng yên 9s không hạ được (dx={best['dx']}, dy={best['dy']}) -> bỏ qua 60s (nghi nhầm vật tĩnh/pet)")
                    return None
                self.locked_target = {"cx": best["cx"], "cy": best["cy"], "dx": best["dx"], "dy": best["dy"],
                                      "type": best.get("type", ""), "t": now,
                                      "born": born, "ref": ref, "kills0": lock.get("kills0", self.kills)}
                return best
            if same:
                self.kills += 1
                pick = fly_targets[0] if (fly_targets and not close_danger) else same[0]
                self.locked_target = {"cx": pick["cx"], "cy": pick["cy"], "dx": pick["dx"], "dy": pick["dy"],
                                      "type": pick.get("type", ""), "t": now,
                                      "born": now, "dx0": pick["dx"], "dy0": pick["dy"], "kills0": self.kills}
                self.add_log("INFO", f"✅ Đã hạ quái (tổng {self.kills}) -> xoay sang {pick.get('type', 'quái')} ({pick['dx']:+d}px)")
                return pick
            if now - lock["t"] <= grace:
                return {"ghost": True, "dx": lock["dx"], "dy": lock.get("dy", 0), "type": lock.get("type", ""),
                        "dist_px": abs(lock["dx"]), "same_floor": True}
            self.kills += 1
            self.locked_target = None
            self.add_log("INFO", f"✅ Đã hạ quái (tổng {self.kills}) -> chuyển sang con tiếp theo")
        if same:
            pick = fly_targets[0] if (fly_targets and not close_danger) else same[0]
            self.locked_target = {"cx": pick["cx"], "cy": pick["cy"], "dx": pick["dx"], "dy": pick["dy"],
                                  "type": pick.get("type", ""), "t": now,
                                  "born": now, "dx0": pick["dx"], "dy0": pick["dy"], "kills0": self.kills}
            return pick
        return None

    def _dash(self, direction: str, extra_wait: float = 0.0, fast_retreat: bool = False):
        """
        Di chuyển lướt tốc độ cao:
        - Với Wizard / Mage (Teleport): giữ hướng rồi gõ phím Teleport (D) trên mặt đất (không nhảy ALT).
        - Với Night Walker / Thief (Flash Jump): nhảy ALT rồi nảy phím Dash (E).
        """
        keys = self.config["keys"]
        jump_k = keys.get("jump", "ALT").upper()
        dash_k = keys.get("dash", "E").upper()
        dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
        if dash_mode in ("TELEPORT", "AUTO"):
            dash_mode = "TELEPORT"
        self.locked_target = None
        gap = float(self.config["thresholds"].get("dash_gap_sec", 0.062))
        self.last_move_time = time.time()
        if dash_mode == "TELEPORT" and direction in ("LEFT", "RIGHT", "UP", "DOWN"):
            anim_need = 0.23 if fast_retreat else (0.25 + extra_wait)
            rem = anim_need - (time.time() - self.last_attack_time)
            if rem > 0.020:
                time.sleep(min(0.26, rem))
            self.hw.send_raw(f"JUMP_{direction}")
            time.sleep(0.14)
            self.last_move_time = time.time()
            return

        self.hw.key_down(direction)
        try:
            anim_need = 0.23 if fast_retreat else (0.25 + extra_wait)
            rem = anim_need - (time.time() - self.last_attack_time)
            if rem > 0.020:
                time.sleep(min(0.26, rem))
            else:
                time.sleep(0.020)
            if dash_mode == "TELEPORT" and dash_k:
                time.sleep(0.085)
                self.hw.key_tap(dash_k)
                time.sleep(0.130)
            elif dash_mode == "WALK" or not dash_k:
                time.sleep(0.35)
            else:
                self.hw.key_tap(jump_k)
                time.sleep(max(0.045, min(0.068, gap)))
                if dash_k:
                    self.hw.key_tap(dash_k)
                time.sleep(0.155 if fast_retreat else 0.175)
        finally:
            self.hw.key_up(direction)
            self.last_move_time = time.time()

    def get_active_profile(self) -> dict:
        m_id = self.config.get("active_map", "ham_mo_3")
        profiles = self.config.setdefault("map_profiles", {})
        if m_id not in profiles:
            if m_id in MAP_PRESETS:
                profiles[m_id] = json.loads(json.dumps(MAP_PRESETS[m_id]))
            else:
                profiles[m_id] = mp.new_profile(self.config["minimap_roi"], name=m_id)
        elif m_id in MAP_PRESETS:
            preset = MAP_PRESETS[m_id]
            profiles[m_id]["good_ropes"] = json.loads(json.dumps(preset.get("good_ropes", [])))
            profiles[m_id]["ropes"] = json.loads(json.dumps(preset.get("ropes", [])))
            profiles[m_id]["platforms"] = json.loads(json.dumps(preset.get("platforms", [])))
        return profiles[m_id]

    def reset_map_to_preset(self, map_id: str | None = None) -> dict:
        """Khôi phục cấu hình bục + dây leo chuẩn cho map đang chọn (폐광3 / 죽은나무의숲4)."""
        map_id = map_id or self.config.get("active_map", "ham_mo_3")
        if map_id not in MAP_PRESETS:
            map_id = "ham_mo_3"
        profiles = self.config.setdefault("map_profiles", {})
        profiles[map_id] = json.loads(json.dumps(MAP_PRESETS[map_id]))
        self.config["active_map"] = map_id
        self.config["minimap_roi"] = dict(MAP_PRESETS[map_id]["minimap_roi"])
        self.tier_cur = None
        self._write_config()
        self.add_log("INFO", f"🎯 Đã nạp lại cấu hình chuẩn cho Map [{profiles[map_id]['name']}]")
        return profiles[map_id]

    def _cloud_vault_paths(self) -> list[str]:
        base_dir = os.path.dirname(os.path.abspath(self.config_path))
        paths = [os.path.join(base_dir, "cloud_vault_ropes.json")]
        for cloud_root in (
            os.path.expanduser(r"~\OneDrive"),
            os.path.expanduser(r"~\Google Drive"),
            os.path.expanduser(r"~\My Drive"),
        ):
            if os.path.isdir(cloud_root):
                c_dir = os.path.join(cloud_root, "MaplePlanet_CloudBackup")
                try:
                    os.makedirs(c_dir, exist_ok=True)
                    paths.append(os.path.join(c_dir, "cloud_vault_ropes.json"))
                except Exception:
                    pass
        return paths

    def _collect_mob_templates_b64(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if not os.path.isdir(self.templates_dir):
            return out
        for root, _, files in os.walk(self.templates_dir):
            for fn in files:
                if fn.lower().endswith(".png"):
                    full_p = os.path.join(root, fn)
                    rel_p = os.path.relpath(full_p, self.templates_dir).replace("\\", "/")
                    try:
                        with open(full_p, "rb") as f:
                            out[rel_p] = base64.b64encode(f.read()).decode("ascii")
                    except Exception:
                        pass
        return out

    def _restore_mob_templates_b64(self, tpl_map: dict):
        if not isinstance(tpl_map, dict) or not tpl_map:
            return
        restored = 0
        for rel_p, b64_str in tpl_map.items():
            try:
                safe_rel = os.path.normpath(str(rel_p)).lstrip("\\/")
                full_p = os.path.join(self.templates_dir, safe_rel)
                os.makedirs(os.path.dirname(full_p), exist_ok=True)
                if not os.path.isfile(full_p):
                    with open(full_p, "wb") as f:
                        f.write(base64.b64decode(b64_str))
                    restored += 1
            except Exception:
                pass
        if restored > 0:
            self.reload_templates()

    def save_cloud_backup(self, email: str = "", webhook_url: str = "") -> dict:
        """Lưu khóa cứng TOÀN BỘ cấu hình, Vòng Tuần Hoàn Khép Kín, Định Vị Quái, Khoảng Trống Xả W & Mẫu Quái lên Cloud Vault."""
        if email:
            self.config["cloud_email"] = email.strip()
        if webhook_url:
            self.config["cloud_webhook_url"] = webhook_url.strip()
        m_id = self.config.get("active_map", "ham_mo_3")
        prof = self.get_active_profile()
        payload = {
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "cloud_email": self.config.get("cloud_email", "barnojohna@gmail.com"),
            "cloud_gdrive_file_id": self.config.get("cloud_gdrive_file_id", ""),
            "active_map": m_id,
            "resolution": self.config.get("resolution", "1280x720"),
            "capture_mode": self.config.get("capture_mode", "SCREEN"),
            "com_port": self.config.get("com_port", "AUTO"),
            "minimap_roi": dict(self.config.get("minimap_roi", {})),
            "captcha_roi": dict(self.config.get("captcha_roi", {})),
            "keys": json.loads(json.dumps(self.config.get("keys", {}))),
            "hotkeys": json.loads(json.dumps(self.config.get("hotkeys", {}))),
            "thresholds": json.loads(json.dumps(self.config.get("thresholds", {}))),
            "telegram": json.loads(json.dumps(self.config.get("telegram", {}))),
            "map_profiles": json.loads(json.dumps(self.config.get("map_profiles", {}))),
            "active_good_ropes": json.loads(json.dumps(prof.get("good_ropes", []))),
            "learned_combat_spec": {
                "closed_cycle_10_steps": [
                    "1. T1 Đáy (Quét 10%..75.5%) -> Leo Dây T1->T2 (x=61.1%, ALT+E RIGHT)",
                    "2. T2 Dưới Phải (Quét 56%..88.5%) -> Leo Dây T2->T3 Giữa (x=67.7%, ALT+E LEFT)",
                    "3. T3 Giữa (Quét dốc 62%..13.5%) -> Nhảy xuống T2 Dưới Trái",
                    "4. T2 Dưới Trái (Quét 8.5%..30%) -> Leo thẳng Dây T2->T3 Trái (x=16.7%, no_exit_jump=True)",
                    "5. T3 Trái (Quét tới x=31.6%) -> Leo Dây T3->T4 Trái (x=31.6%, ALT+E LEFT)",
                    "6. T4 Trên Trái (Quét 7.5%..36.5%) -> Nhảy xuống T3 Giữa",
                    "7. T3 Giữa (Quét sang x=58.1%) -> Leo Dây T3->T4 Phải (x=58.1%, ALT+E RIGHT)",
                    "8. T4 Trên Phải (Quét 59.5%..92.5%) -> Nhảy xuống T3 -> T2 Phải",
                    "9. T2 Dưới Phải (Quét về cầu thang x=34.0%) -> Đi bộ xuống T1 Đáy",
                    "10. Hố Phải T1 (Nếu rơi x>=78.2%) -> Leo Dây Hố Phải (x=75.3%, ALT+E LEFT) lên lại T1",
                ],
                "sweet_spot_w_px": [125, 365],
                "slope_dy_compensation": True,
                "open_space_finder": "ABSOLUTE_FLOOR_FLANK_SCORER_V2",
            },
            "mob_templates_b64": self._collect_mob_templates_b64(),
        }
        saved_files = []
        for p in self._cloud_vault_paths():
            try:
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2, ensure_ascii=False)
                saved_files.append(p)
            except Exception:
                pass
        wh = self.config.get("cloud_webhook_url", "").strip()
        cloud_pushed = False
        if wh.startswith("http"):
            try:
                req = urllib.request.Request(
                    wh,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=4).read()
                cloud_pushed = True
            except Exception:
                pass
        self._write_config()
        self.add_log(
            "INFO",
            f"☁️ Đã lưu toàn bộ Cấu Hình, Vòng Tuần Hoàn, Khoảng Trống W & Mẫu Quái [{prof.get('name')}] lên Cloud ({payload['cloud_email']}) lúc {payload['saved_at']}!",
        )
        return {"ok": True, "saved_at": payload["saved_at"], "cloud_email": payload["cloud_email"], "files": saved_files, "cloud_pushed": cloud_pushed, "good_ropes": payload["active_good_ropes"]}

    def restore_cloud_backup(self) -> dict:
        """Khôi phục nguyên trạng 100% Cấu Hình, Tọa Độ Leo Dây, Khoảng Trống W & Mẫu Quái từ Cloud Vault (để sang máy khác chạy y hệt máy này)."""
        for p in reversed(self._cloud_vault_paths()):
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("map_profiles"):
                        self.config["map_profiles"] = data["map_profiles"]
                        m_id = data.get("active_map", self.config.get("active_map", "ham_mo_3"))
                        self.config["active_map"] = m_id
                        if m_id in MAP_PRESETS and data["map_profiles"].get(m_id):
                            MAP_PRESETS[m_id]["good_ropes"] = json.loads(json.dumps(data["map_profiles"][m_id].get("good_ropes", MAP_PRESETS[m_id].get("good_ropes", []))))
                            MAP_PRESETS[m_id]["ropes"] = json.loads(json.dumps(data["map_profiles"][m_id].get("ropes", MAP_PRESETS[m_id].get("ropes", []))))
                            MAP_PRESETS[m_id]["platforms"] = json.loads(json.dumps(data["map_profiles"][m_id].get("platforms", MAP_PRESETS[m_id].get("platforms", []))))
                    for k_dict in ("minimap_roi", "captcha_roi", "keys", "hotkeys", "thresholds", "telegram"):
                        if isinstance(data.get(k_dict), dict):
                            self.config.setdefault(k_dict, {}).update(data[k_dict])
                    for k_str in ("resolution", "capture_mode", "cloud_email", "cloud_gdrive_file_id"):
                        if data.get(k_str):
                            self.config[k_str] = data[k_str]
                    if data.get("mob_templates_b64"):
                        self._restore_mob_templates_b64(data["mob_templates_b64"])
                    self._write_config()
                    self.add_log("INFO", f"📥 Đã khôi phục 100% Cấu Hình & Tọa Độ Chuẩn từ Cloud ({data.get('cloud_email')}, bản lưu {data.get('saved_at')})!")
                    return {"ok": True, "saved_at": data.get("saved_at"), "cloud_email": data.get("cloud_email"), "profile": self.get_active_profile()}
                except Exception as e:
                    return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "Chưa có bản lưu Cloud"}

    def set_farm_mode(self, farm_mode: str) -> dict:
        prof = self.get_active_profile()
        prof["farm_mode"] = farm_mode
        if farm_mode == "RIGHT_LONG_PLAT":
            prof["farm_zone"] = {"x1": 56.2, "x2": 88.5, "y1": 28.0, "y2": 44.0}
            self.add_log("INFO", "🎯 Chế độ Farm: Khóa cứng [Bục Phải Dài X: 56%..88%] (Bãi Zombie Tầng 3)")
        elif farm_mode == "BOTTOM_FLOOR":
            prof["farm_zone"] = {"x1": 6.0, "x2": 94.0, "y1": 60.0, "y2": 78.0}
            self.add_log("INFO", "🎯 Chế độ Farm: Khóa cứng [Tầng Đáy Dài X: 6%..94%] (Bãi Zombie Tầng 1)")
        elif farm_mode == "VERTICAL_CYCLE":
            prof["farm_zone"] = None
            self.tier_cur = None
            self.add_log("INFO", "🎯 Chế độ Farm: [Chạy Vòng Tầng] - cày từng tầng rồi leo lên / nhảy xuống, cân bằng toàn map")
        elif farm_mode == "T3_SLOPE":
            prof["farm_zone"] = None
            self.add_log("INFO", "🎯 Chế độ Farm: Khóa cứng [Tầng 3 Dốc Giữa]")
        else:
            prof["farm_zone"] = None
            self.add_log("INFO", f"🎯 Chế độ Farm: [{farm_mode}] - Khóa bục hiện tại")
        self._write_config()
        return prof

    def scan_current_map(self) -> dict:
        """Tự động dò khung Minimap + Quét toàn bộ các Bục đứng (Platforms) trên Map hiện tại."""
        with self.frame_lock:
            frame = None if self.latest_frame_bgr is None else self.latest_frame_bgr.copy()
        if frame is None:
            self.add_log("WARN", "Chưa có hình ảnh game để quét Map!")
            return self.get_active_profile()

        tw, th = self.get_resolution()
        sx, sy = REF_WIDTH / tw, REF_HEIGHT / th
        detected_rect = mp.detect_minimap_rect(frame)
        if detected_rect:
            rx, ry, rw, rh = detected_rect
            self.config["minimap_roi"] = {
                "x": int(round(rx * sx)),
                "y": int(round(ry * sy)),
                "w": int(round(rw * sx)),
                "h": int(round(rh * sy)),
            }

        roi = self.scaled_roi("minimap_roi")
        crop = frame[roi["y"] : roi["y"] + roi["h"], roi["x"] : roi["x"] + roi["w"]]
        plats = mp.detect_platforms(crop)

        prof = self.get_active_profile()
        prof["minimap_roi"] = dict(self.config["minimap_roi"])
        # Map đã có hồ sơ chuẩn thì giữ bục + dây leo chuẩn (quét chỉ dùng để dò khung minimap)
        m_id = self.config.get("active_map")
        if m_id in MAP_PRESETS and len(plats) >= 3:
            prof["platforms"] = json.loads(json.dumps(MAP_PRESETS[m_id]["platforms"]))
            prof["ropes"] = json.loads(json.dumps(MAP_PRESETS[m_id]["ropes"]))
        else:
            prof["platforms"] = plats
        self._write_config()
        self.add_log("INFO", f"🗺️ Đã quét Map [{prof.get('name')}]: xác nhận {len(prof['platforms'])} bục đứng!")
        return prof

    def select_or_create_map(self, map_id: str, map_name: str | None = None) -> dict:
        map_id = map_id.strip() or "map_moi"
        profiles = self.config.setdefault("map_profiles", {})
        if map_id not in profiles:
            profiles[map_id] = mp.new_profile(self.config["minimap_roi"], name=map_name or map_id)
        elif map_name:
            profiles[map_id]["name"] = map_name
        self.config["active_map"] = map_id
        self.config["minimap_roi"] = dict(profiles[map_id].get("minimap_roi", self.config["minimap_roi"]))
        self._write_config()
        self.reload_templates()
        self.add_log("INFO", f"🗺️ Đã chuyển sang hồ sơ Map: {profiles[map_id]['name']}")
        return profiles[map_id]

    def update_map_zones(self, farm_zone=None, add_obstacle=None, clear_zones: bool = False) -> dict:
        prof = self.get_active_profile()
        if clear_zones:
            prof["farm_zone"] = None
            prof["obstacles"] = []
            self.add_log("INFO", "🧹 Đã xóa Vùng cày & Vật cản tùy chỉnh trên Map hiện tại")
        if farm_zone is not None:
            prof["farm_zone"] = farm_zone
            self.add_log("INFO", f"🟢 Đã đặt Vùng Cày (Bục cố định): X={farm_zone['x1']}%..{farm_zone['x2']}%")
        if add_obstacle is not None:
            prof.setdefault("obstacles", []).append(add_obstacle)
            self.add_log("INFO", f"🔴 Đã thêm Vật Cản / Hố Cấm: X={add_obstacle['x1']}%..{add_obstacle['x2']}%")
        self._write_config()
        return prof

    def _get_current_safe_bounds(self) -> tuple[float, float, dict | None]:
        th = self.config["thresholds"]
        def_min, def_max = float(th.get("patrol_min_x", 8)), float(th.get("patrol_max_x", 92))
        prof = self.get_active_profile()
        if not self.player_pos["detected"]:
            return def_min, def_max, None
        lo, hi, plat = mp.get_safe_bounds(
            prof, self.player_pos["x_pct"], self.player_pos["y_pct"], def_min, def_max
        )
        self.current_plat_name = plat.get("name", f"Bục Y={plat['y']}%") if plat else "Đang bay / Chuyển tầng"
        if not th.get("auto_lock_platform", True):
            return def_min, def_max, plat
        return lo, hi, plat

    def _find_open_space_retreat(self, mob_dir: str, px: float, safe_min_x: float, safe_max_x: float) -> tuple[str, int]:
        """
        Thuật toán TÌM KHOẢNG TRỐNG TUYỆT ĐỐI TRÊN TẦNG (Absolute Floor Open-Space Finder):
        - Quét toàn bộ diện tích bục hiện tại [safe_min_x, safe_max_x] và tọa độ tất cả quái cùng tầng.
        - Mô phỏng 4 phương án lướt ALT+E:
          + (away_dir, 1): lùi 1 nhịp (~205px) về phía ngược quái
          + (away_dir, 2): lùi 2 nhịp (~400px) về phía ngược quái
          + (mob_dir, 1): phóng 1 nhịp (~205px) vượt qua đầu quái
          + (mob_dir, 2): phóng 2 nhịp (~400px) vượt hẳn ra khoảng trống sau lưng đàn quái
        - Chấm điểm từng điểm đáp dựa trên:
          1) Khoảng trống sạch quái (min_clear >= 145px để không bị đấm gần <125px).
          2) Rơi đúng vào TẦM NGỌT XẢ W (150px .. 345px tính từ con quái gần nhất) để đáp xuống là xả W trúng tuyệt đối 100%.
          3) Ưu tiên vị trí đứng ở RÌA NGOÀI đàn quái (tất cả quái dồn về 1 phía trước mặt, không bị kẹp giữa 2 con).
          4) Chống kẹt bậc dốc: nếu nhịp lùi trước đó theo hướng d bị kẹt địa hình (|dx_pct| < 1.2%), tự động ưu tiên hướng ngược lại hoặc phóng 2 nhịp.
        """
        away_dir = "LEFT" if mob_dir == "RIGHT" else "RIGHT"
        mobs = [m_ for m_ in self.screen_monsters if m_.get("same_floor") and not m_.get("ghost") and m_.get("dy", 0) >= -60]
        room_away = max(0.0, (px - safe_min_x) if away_dir == "LEFT" else (safe_max_x - px))
        room_mob = max(0.0, (px - safe_min_x) if mob_dir == "LEFT" else (safe_max_x - px))
        if self.minimap_room and (self.minimap_room["LEFT"] + self.minimap_room["RIGHT"]) > 6.0:
            room_away = min(room_away, self.minimap_room[away_dir])
            room_mob = min(room_mob, self.minimap_room[mob_dir])

        now = time.time()
        stuck_dir = (
            getattr(self, "last_retreat_stuck_dir", None)
            if (now - getattr(self, "last_retreat_stuck_time", 0.0)) < 2.8
            else None
        )

        def _score_option(d: str, steps: int, room_avail: float) -> float | None:
            need_room = 10.8 if steps == 1 else 20.5
            if room_avail < need_room:
                return None
            shift = (-205.0 * steps) if d == "LEFT" else (205.0 * steps)
            dists = [abs(m_["dx"] - shift) for m_ in mobs]
            min_clear = min(dists) if dists else 245.0
            if min_clear >= 145.0:
                score = 500.0
            elif min_clear >= 122.0:
                score = 240.0 + min_clear
            else:
                score = min_clear

            if 150.0 <= min_clear <= 345.0:
                score += 180.0 - abs(min_clear - 240.0) * 0.45
            elif min_clear > 345.0:
                score += max(0.0, 95.0 - (min_clear - 345.0) * 0.35)

            near_new_dxs = [m_["dx"] - shift for m_ in mobs if abs(m_["dx"] - shift) <= 380.0]
            if near_new_dxs and (all(x >= -10 for x in near_new_dxs) or all(x <= 10 for x in near_new_dxs)):
                score += 85.0

            if d == away_dir and steps == 1:
                score += 35.0
            if steps == 1:
                score += 15.0
            if stuck_dir == d:
                score -= (380.0 if steps == 1 else 160.0)
            return score

        candidates = []
        for d, r_avail in ((away_dir, room_away), (mob_dir, room_mob)):
            for steps in (1, 2):
                sc = _score_option(d, steps, r_avail)
                if sc is not None:
                    candidates.append((sc, d, steps))

        if candidates:
            _, best_dir, best_steps = max(candidates, key=lambda x: x[0])
            return best_dir, best_steps
        return (away_dir, 1) if room_away >= room_mob else (mob_dir, 1)

    def _choose_retreat_dir(self, mob_dir: str, px: float, safe_min_x: float, safe_max_x: float) -> str:
        d, _ = self._find_open_space_retreat(mob_dir, px, safe_min_x, safe_max_x)
        return d

    def _on_rope(self, prof: dict):
        """
        Nhân vật có đang BÁM DÂY không? (dựa trên vị trí chấm vàng so với các dây trong hồ sơ map).
        Trên dây, phím Trái/Phải và phím W không làm nhân vật di chuyển: phải bấm UP/DOWN để leo hoặc ALT+hướng để nhảy khỏi dây.
        """
        if not self.player_pos.get("detected"):
            return None
        px, py = self.player_pos["x_pct"], self.player_pos["y_pct"]
        now = time.time()
        if (
            now - self.pos_still_since < 2.8
            or now - self.last_attack_time < 2.5
            or now - self.last_move_time < 2.0
            or py >= 83.5
        ):
            return None
        for pl in prof.get("platforms", []):
            if pl["x1"] - 1.0 <= px <= pl["x2"] + 1.0 and abs(mp._plat_y_at_x(pl, px) - py) <= 7.5:
                return None
        for r in prof.get("ropes", []):
            if abs(px - float(r["x"])) <= 2.2 and float(r["y_top"]) - 12.0 <= py <= float(r["y_bot"]) + 4.0:
                return r
        for g in prof.get("good_ropes", []):
            y_hi = 86.0 if g.get("from_floor") == 1 else (66.0 if g.get("from_floor") == 2 else 48.0)
            y_lo = float(g.get("exit_y", 20.0)) - 6.0
            if abs(px - float(g["x"])) <= 2.2 and y_lo <= py <= y_hi:
                return {"name": f"Dây x={g['x']}%", "x": g["x"], "exit_side": g.get("exit_side"), "dash_chain": g.get("dash_chain", 2)}
        return None

    def _rope_step(self, rope: dict, px: float):
        """Đang bám dây: leo lên đỉnh dây rồi nhảy + lướt ALT+E tới cuối bục."""
        keys = self.config["keys"]
        self.rope_tries += 1
        want = "UP" if self.cycle_dir == "UP" else "DOWN"
        now = time.time()
        if now - self.last_rope_log > 2.5:
            self.last_rope_log = now
            self.add_log("INFO", f"🧗 Đang bám dây [{rope.get('name')}] -> leo {want} (lần {self.rope_tries})")
        good_specs = MAP_PRESETS.get(self.config.get("active_map"), {}).get("good_ropes", [])
        matched = [g_ for g_ in good_specs if abs(g_["x"] - px) < 5.0]
        py_now = self.player_pos.get("y_pct", 50.0)
        exit_y = matched[0].get("exit_y") if matched else None
        up_sec = float(matched[0].get("up_sec", 1.80)) if matched else 1.50
        no_exit_jump = bool(matched[0].get("no_exit_jump", False)) if matched else False
        if self.rope_tries >= 2 or py_now < 12.0 or (exit_y is not None and py_now <= float(exit_y) + 0.8):
            side = rope.get("exit_side")
            chain = int(rope.get("dash_chain", 2))
            if not side:
                if matched:
                    side = matched[0].get("exit_side", "LEFT")
                    chain = int(matched[0].get("dash_chain", 2))
                else:
                    room = self.minimap_room or {}
                    side = "LEFT" if room.get("LEFT", 0) >= room.get("RIGHT", 0) else "RIGHT"
            if no_exit_jump:
                self.current_playbook = f"LEO_THANG_LEN_BUC_{side}"
                self.hw.key_up("UP")
                time.sleep(0.04)
                self.hw.key_down(side)
                time.sleep(0.28)
                self.hw.key_up(side)
                self.last_move_time = time.time()
                self.rope_tries = 0
                return
            self.current_playbook = f"NHAY_KHOI_DAY_LUOT_CUOI_{side}"
            self.add_log("INFO", f"🦘 Đỉnh dây [{rope.get('name')}] -> bay {side} (ALT+E) lên bục")
            self.hw.key_up("UP")
            time.sleep(0.035)
            self.hw.key_down(side)
            try:
                time.sleep(0.055)
                self.hw.key_tap(keys["jump"], 62)
                time.sleep(0.095)
                if keys.get("dash"):
                    self.hw.key_tap(keys["dash"], 50)
                    time.sleep(0.085)
                    self.hw.key_tap(keys["dash"], 45)
                time.sleep(0.46)
            finally:
                self.hw.key_up(side)
            time.sleep(0.035)
            for _ in range(max(0, chain - 1)):
                self._dash(side)
            self.last_move_time = time.time()
            self.rope_tries = 0
            return
        self.current_playbook = f"BAM_DAY_LEO_{want}"
        self.last_move_time = time.time()
        self.hw.key_down(want)
        try:
            t_end = time.time() + up_sec
            while time.time() < t_end and self.running:
                if exit_y is not None and self.player_pos.get("detected") and self.player_pos["y_pct"] <= float(exit_y):
                    time.sleep(0.06)
                    break
                time.sleep(0.03)
        finally:
            self.hw.key_up(want)
            self.last_move_time = time.time()

    def _walk(self, direction: str, seconds: float, allow_edge: bool = False, stop_on_mob: bool = False):
        """
        Đi bộ liên tục (giữ phím hướng), kiểm tra mỗi 30ms:
        - Nếu stop_on_mob=True và vừa phát hiện quái cùng tầng vào tầm ném W -> nhả phím dừng ngay lập tức để xả W liền mạch.
        - Tự ngắt trước mép bục (<2.2%) trừ khi allow_edge=True.
        """
        if not allow_edge and direction in ("LEFT", "RIGHT") and self.minimap_room:
            room = self.minimap_room.get(direction, 99.0)
            if room < 2.2:
                return False
            seconds = min(seconds, max(0.04, (room - 1.8) * 0.11))
        th = self.config["thresholds"]
        min_px = float(th.get("min_attack_dist_px", 125))
        max_px = min(355.0, max(280.0, float(th.get("max_attack_dist_px", 365))))
        self.last_move_time = time.time()
        self.hw.key_down(direction)
        end_t = time.time() + max(0.04, seconds)
        try:
            while time.time() < end_t and self.running:
                if not allow_edge and direction in ("LEFT", "RIGHT") and self.minimap_room:
                    if self.minimap_room.get(direction, 99.0) < 2.0:
                        break
                if stop_on_mob:
                    mobs = [m_ for m_ in self.screen_monsters if m_.get("same_floor") and not m_.get("ghost")]
                    if any(min_px + 10.0 <= m_["dist_px"] <= max_px - 20.0 for m_ in mobs):
                        break
                    if any(m_["dist_px"] < min_px for m_ in mobs):
                        break
                time.sleep(0.022)
        finally:
            self.hw.key_up(direction)
            self.last_move_time = time.time()
        return True

    @staticmethod
    def _floor_of_y(y: float, x: float = 50.0) -> int:
        """Tầng theo tọa độ chấm vàng chuẩn hóa (học chuẩn từ 5703 mẫu thực tế 10 phút của anh Bin ở 폐광3)."""
        if y >= 72.5:
            return 1
        if y >= 46.5 or (x < 35.0 and y >= 41.2) or (x > 68.5 and y >= 41.2):
            return 2
        if (x <= 40.5 and y < 23.8) or (x >= 56.5 and y < 28.5) or y < 19.5:
            return 4
        return 3

    def _reset_floor_sweep(self, px: float):
        self.floor_min_x = px
        self.floor_max_x = px

    def _get_floor_sweep_dir(self, tier: int, px: float) -> tuple[str | None, float, float]:
        if self.config.get("active_map") != "ham_mo_3":
            return None, 0.0, 100.0
        min_seen = min(getattr(self, "floor_min_x", px), px)
        max_seen = max(getattr(self, "floor_max_x", px), px)

        first_dir = None
        if tier == 1:
            req_lo, req_hi = 10.0, 75.5
        elif tier == 2:
            if px < 38.0:
                req_lo, req_hi = 8.5, 30.0
                first_dir = "LEFT"
            elif len(self.t4_sides_done) >= 2:
                req_lo, req_hi = 45.0, 90.0
                first_dir = "RIGHT"
            else:
                req_lo, req_hi = 56.0, 88.5
                first_dir = "RIGHT"
        elif tier == 3:
            if not getattr(self, "t2_left_done", False):
                req_lo, req_hi = 13.5, 62.0
                first_dir = "RIGHT"
            elif "LEFT" not in self.t4_sides_done:
                req_lo, req_hi = 18.0, 31.5
                first_dir = "LEFT"
            elif "RIGHT" not in self.t4_sides_done:
                req_lo, req_hi = 41.0, 57.5
                first_dir = "LEFT"
            else:
                req_lo, req_hi = 56.0, 63.0
                first_dir = "LEFT"
        else:
            if px >= 45.0:
                req_lo, req_hi = 59.5, 92.5
                first_dir = "RIGHT"
            else:
                req_lo, req_hi = 7.5, 36.5
                first_dir = "LEFT"

        need_left = min_seen > req_lo
        need_right = max_seen < req_hi
        if need_left and need_right:
            if first_dir in ("LEFT", "RIGHT"):
                return first_dir, req_lo, req_hi
            return ("LEFT" if abs(px - req_lo) <= abs(req_hi - px) else "RIGHT"), req_lo, req_hi
        if need_left:
            return "LEFT", req_lo, req_hi
        if need_right:
            return "RIGHT", req_lo, req_hi
        return None, req_lo, req_hi

    def _update_tier_cur(self, py: float, px: float, now: float) -> int:
        """Cập nhật tầng hiện tại có chống nhiễu khi nhảy (debounce 3 nhịp liên tiếp)."""
        tier_now = self._floor_of_y(py, px)
        if self.tier_cur is None:
            self.tier_cur = tier_now
            self.tier_since = now
            self.last_mob_seen = now
            self.transit_tries = 0
            self.tier_pending = None
            self.tier_pending_hits = 0
            self._reset_floor_sweep(px)
            return self.tier_cur
        if tier_now != self.tier_cur:
            if getattr(self, "tier_pending", None) == tier_now:
                self.tier_pending_hits = getattr(self, "tier_pending_hits", 0) + 1
            else:
                self.tier_pending = tier_now
                self.tier_pending_hits = 1
            if self.tier_pending_hits >= 3:
                self.add_log("INFO", f"🧭 Đã tới Tầng {tier_now} - bắt đầu quét & hạ gục toàn bộ quái tầng này")
                self.tier_cur = tier_now
                self.tier_since = now
                self.last_mob_seen = now
                self.transit_tries = 0
                self.tier_pending = None
                self.tier_pending_hits = 0
                self._reset_floor_sweep(px)
                if tier_now == 3:
                    self.t2_right_climbed = True
                elif tier_now == 2 and px < 38.0:
                    self.t2_left_done = True
                elif tier_now >= 4:
                    self.t2_right_climbed = True
                    self.t4_sides_done.add("RIGHT" if px >= 45.0 else "LEFT")
        else:
            self.tier_pending = None
            self.tier_pending_hits = 0
        return self.tier_cur

    def _climb_begin(self, floor0: int, rope_override: dict | None = None):
        py = self.player_pos["y_pct"]
        px = self.player_pos.get("x_pct", 50.0)
        raw_y = self.player_pos.get("raw_y_pct", py)
        all_specs = [
            g for g in MAP_PRESETS.get(self.config.get("active_map"), {}).get("good_ropes", [])
            if g.get("from_floor") == floor0
        ]
        target_rope = rope_override
        if target_rope is None and all_specs:
            if floor0 == 1:
                if px >= 78.2 and raw_y >= 91.0:
                    pit_ropes = [g for g in all_specs if g.get("to_floor") == 1]
                    target_rope = pit_ropes[0] if pit_ropes else min(all_specs, key=lambda g_: abs(g_["x"] - px))
                else:
                    up_ropes = [g for g in all_specs if g.get("to_floor", 2) == 2]
                    target_rope = up_ropes[0] if up_ropes else min(all_specs, key=lambda g_: abs(g_["x"] - px))
            elif floor0 == 2 and len(all_specs) >= 2:
                # Học theo anh Bin: ở Tầng 2 Dưới Trái (px < 38%) thì leo Dây T2->T3 Trái (x=16.7%); ở Tầng 2 Dưới Phải thì leo Dây T2->T3 Giữa (x=67.7%)
                if px < 38.0:
                    target_rope = min(all_specs, key=lambda g_: g_["x"])
                else:
                    target_rope = max(all_specs, key=lambda g_: g_["x"])
            elif floor0 == 3 and len(all_specs) >= 2:
                if "LEFT" not in self.t4_sides_done:
                    target_rope = min(all_specs, key=lambda g_: g_["x"])
                elif "RIGHT" not in self.t4_sides_done:
                    target_rope = max(all_specs, key=lambda g_: g_["x"])
                elif self.last_t4_rope_x is not None:
                    other = [g_ for g_ in all_specs if abs(g_["x"] - self.last_t4_rope_x) > 5.0]
                    target_rope = other[0] if other else min(all_specs, key=lambda g_: abs(g_["x"] - px))
                else:
                    target_rope = min(all_specs, key=lambda g_: abs(g_["x"] - px))
            else:
                target_rope = min(all_specs, key=lambda g_: abs(g_["x"] - px))

        self.climb = {
            "phase": "ALIGN",
            "t0": time.time(),
            "floor0": floor0,
            "y0": py,
            "last_y": py,
            "moved": False,
            "still": 0,
            "tries": 0,
            "exit_side": target_rope.get("exit_side", self.exit_side_pref) if target_rope else self.exit_side_pref,
            "dash_chain": int(target_rope.get("dash_chain", 2)) if target_rope else 2,
            "no_exit_jump": bool(target_rope.get("no_exit_jump", False)) if target_rope else False,
            "exit_y": float(target_rope["exit_y"]) if (target_rope and target_rope.get("exit_y") is not None) else (py - 16.0),
            "exit_raw_y": float(target_rope.get("exit_raw_y", target_rope["exit_y"])) if (target_rope and target_rope.get("exit_y") is not None) else (py - 16.0),
            "up_sec": float(target_rope.get("up_sec", 0.80)) if target_rope else 0.75,
            "target_rope": target_rope,
            "exit_tries": 0,
            "rope_key": None,
        }
        if target_rope:
            rname = target_rope.get("name", f"x={target_rope['x']}%")
            to_fl = target_rope.get("to_floor", floor0 + 1)
            self.add_log("INFO", f"🧗 Hết quái Tầng {floor0} -> chạy thẳng tới tọa độ dây đã nhớ [{rname}] để leo lên Tầng {to_fl}")
        else:
            self.add_log("INFO", f"🧗 Hết quái Tầng {floor0} -> tìm dây leo lên tầng trên")

    def _climb_end(self, ok: bool, reason: str = ""):
        if ok:
            self.climb_fail_streak = 0
            self.add_log("INFO", f"✅ Đã leo lên tầng mới {reason}")
            if self.player_pos.get("detected"):
                px_e = self.player_pos["x_pct"]
                py_e = self.player_pos["y_pct"]
                self._reset_floor_sweep(px_e)
                self.tier_cur = self._floor_of_y(py_e, px_e)
                if self.tier_cur == 3:
                    self.t2_right_climbed = True
                elif self.tier_cur >= 4:
                    self.t2_right_climbed = True
                    self.t4_sides_done.add("RIGHT" if px_e >= 45.0 else "LEFT")
        else:
            self.climb_fail_streak += 1
            self.add_log("WARN", f"⚠️ Leo dây thất bại ({reason}) - lần {self.climb_fail_streak}")
            self.climb_cooldown_until = time.time() + 12.0
        self.climb = None
        self.tier_since = time.time()
        self.last_mob_seen = time.time()

    def _climb_tick(self) -> bool:
        """Một bước của máy trạng thái leo dây: ALIGN (tìm + căn dây) -> UP (bám và leo) -> EXIT (nhảy khỏi dây lên bục)."""
        c = self.climb
        if not c:
            return False
        keys = self.config["keys"]
        now = time.time()
        py = self.player_pos["y_pct"]
        if now - c["t0"] > 35:
            self._climb_end(False, "quá 35s")
            return False

        if c["phase"] == "ALIGN":
            ps = self.player_screen
            if not ps.get("detected") and not self.player_pos.get("detected"):
                time.sleep(0.08)
                return True

            # CHẾ ĐỘ TỌA ĐỘ DÂY ĐÃ GHI NHỚ (Học trực tiếp từ cách anh Bin leo dây ở 폐광3):
            # Cứ muốn leo dây ở tầng nào là chạy thẳng tới đúng tọa độ `x` của dây tầng đó rồi nhảy bám dây luôn!
            tr = c.get("target_rope")
            if tr and self.player_pos.get("detected"):
                px_pct = self.player_pos["x_pct"]
                raw_y_now = self.player_pos.get("raw_y_pct", py)
                if c["floor0"] == 1 and float(tr["x"]) < 70.0 and px_pct >= 78.2 and raw_y_now >= 91.0:
                    pit_ropes = [
                        g for g in MAP_PRESETS.get(self.config.get("active_map"), {}).get("good_ropes", [])
                        if g.get("from_floor") == 1 and g.get("to_floor") == 1
                    ]
                    if pit_ropes:
                        tr = pit_ropes[0]
                        c["target_rope"] = tr
                        c["exit_side"] = tr.get("exit_side", "LEFT")
                        c["dash_chain"] = int(tr.get("dash_chain", 1))
                        c["exit_y"] = float(tr.get("exit_y", 80.6))
                        c["up_sec"] = float(tr.get("up_sec", 1.90))
                gx = float(tr["x"])
                diff_pct = gx - px_pct
                if abs(diff_pct) > 0.50:
                    side = "RIGHT" if diff_pct > 0 else "LEFT"
                    self.current_playbook = f"TOI_TOA_DO_DAY_x{gx:.1f} ({diff_pct:+.1f}%)"
                    if (
                        c["floor0"] == 3
                        and gx >= 56.0
                        and 50.5 <= px_pct <= 56.5
                        and diff_pct > 1.2
                    ) or (
                        c.get("last_align_x") is not None
                        and abs(px_pct - c["last_align_x"]) < 0.15
                        and abs(diff_pct) > 4.5
                    ):
                        self.hw.key_down(side)
                        time.sleep(0.05)
                        self.hw.key_tap(keys["jump"], 58)
                        time.sleep(0.22)
                        self.hw.key_up(side)
                    elif abs(diff_pct) > 12.5 and (self.minimap_room or {}).get(side, 99.0) >= 12.5:
                        self._dash(side, fast_retreat=True)
                        time.sleep(0.10)
                    elif abs(diff_pct) > 2.2:
                        max_dur = min(0.50, max(0.08, abs(diff_pct) * 0.050))
                        self.last_move_time = time.time()
                        self.hw.key_down(side)
                        t_end = time.time() + max_dur
                        try:
                            while time.time() < t_end and self.running:
                                px_now = self.player_pos.get("x_pct", px_pct)
                                rem = gx - px_now
                                if abs(rem) <= 0.45 or (side == "RIGHT" and rem <= 0.35) or (side == "LEFT" and rem >= -0.35):
                                    break
                                time.sleep(0.018)
                        finally:
                            self.hw.key_up(side)
                            self.last_move_time = time.time()
                    else:
                        dur = max(0.022, min(0.085, abs(diff_pct) * 0.032))
                        self.hw.key_down(side)
                        time.sleep(dur)
                        self.hw.key_up(side)
                        self.last_move_time = time.time()
                    c["last_align_x"] = px_pct
                    time.sleep(0.08)
                    return True

                # Đã đứng đúng tọa độ dây đã nhớ (|px_pct - gx| <= 0.50%):
                # Nhả hoàn toàn LEFT/RIGHT và dừng 0.15s để triệt tiêu 100% quán tính ngang -> nhảy thẳng đứng 90 độ bám dây!
                self.hw.key_up("LEFT")
                self.hw.key_up("RIGHT")
                if c.get("tries", 0) >= 1:
                    nudge_dir = "RIGHT" if diff_pct >= 0 else "LEFT"
                    if c.get("tries", 0) % 2 == 0:
                        nudge_dir = "LEFT" if nudge_dir == "RIGHT" else "RIGHT"
                    self.hw.key_down(nudge_dir)
                    time.sleep(0.035 if c.get("tries", 0) == 1 else 0.050)
                    self.hw.key_up(nudge_dir)
                time.sleep(0.15)

                self.last_grab_x = self.player_pos.get("x_pct", px_pct)
                if c["floor0"] == 3:
                    self.last_t4_rope_x = gx
                c["rope_key"] = int(gx // 4)
                c["exit_side"] = tr.get("exit_side", self.exit_side_pref)
                c["dash_chain"] = int(tr.get("dash_chain", 1))
                c["no_exit_jump"] = bool(tr.get("no_exit_jump", False))
                c["exit_y"] = float(tr.get("exit_y", py - 16.0))
                c["exit_raw_y"] = float(tr.get("exit_raw_y", c["exit_y"]))
                c["up_sec"] = float(tr.get("up_sec", 2.45))
                exit_y_target = c["exit_y"]
                exit_raw_target = c["exit_raw_y"]
                y_before = self.player_pos.get("y_pct", py)
                raw_before = self.player_pos.get("raw_y_pct", y_before)
                min_y_seen = y_before
                min_raw_seen = raw_before
                self.current_playbook = f"NHAY_BAM_DAY_x{gx:.1f}"
                self.last_move_time = time.time()
                t_up0 = time.time()
                last_prog_t = t_up0
                full_up_sec = float(c["up_sec"])
                min_hold_sec = full_up_sec * 0.82
                self.hw.key_down("UP")
                try:
                    time.sleep(0.045)
                    self.hw.key_tap(keys["jump"], 68)
                    t_end = t_up0 + full_up_sec
                    is_scroll_rope = (c["floor0"] == 2)
                    while time.time() < t_end and self.running:
                        el = time.time() - t_up0
                        if self.player_pos.get("detected"):
                            y_cur = self.player_pos["y_pct"]
                            raw_cur = self.player_pos.get("raw_y_pct", y_cur)
                            if y_cur < min_y_seen - 0.3:
                                min_y_seen = y_cur
                                last_prog_t = time.time()
                            if raw_cur < min_raw_seen - 0.3:
                                min_raw_seen = raw_cur
                                last_prog_t = time.time()
                            if el >= (1.35 if is_scroll_rope else 0.72) and min_y_seen >= y_before - 1.8 and min_raw_seen >= raw_before - 1.8:
                                # Nhảy hụt dây (vẫn đứng dưới đất) -> nhả UP ngay để nhích căn lại
                                break
                            if c.get("no_exit_jump") and el >= 2.85 and raw_cur <= exit_raw_target + 0.6:
                                # Dây leo thẳng lên mặt bục (Dây x=16.7%): giữ thêm 0.18s để nhân vật bước hẳn lên sàn bục
                                time.sleep(0.18)
                                break
                            if not is_scroll_rope and el >= min_hold_sec and (y_cur < y_before - 5.5 or raw_cur < raw_before - 5.5) and (y_cur <= exit_y_target or raw_cur <= exit_raw_target):
                                time.sleep(0.05)
                                break
                            if not is_scroll_rope and el >= max(1.15, full_up_sec * 0.65) and (min_y_seen < y_before - 4.0 or min_raw_seen < raw_before - 4.0) and (time.time() - last_prog_t) >= 0.38:
                                # Đã chạm kịch đỉnh dây/cột (y ngừng giảm suốt 0.38s) -> nhả UP để nhảy sang bục ngay!
                                break
                        time.sleep(0.025)
                finally:
                    self.hw.key_up("UP")
                    time.sleep(0.04)
                    self.last_move_time = time.time()

                y_after = self.player_pos.get("y_pct", y_before)
                raw_after = self.player_pos.get("raw_y_pct", raw_before)
                c["t0"] = time.time()
                if c.get("no_exit_jump"):
                    if raw_after <= exit_raw_target + 2.2 or y_after <= exit_y_target + 2.2:
                        c["moved"] = True
                        c["last_y"] = y_after
                        c["phase"] = "EXIT"
                    elif y_after < y_before - 2.5 or raw_after < raw_before - 1.5:
                        c["moved"] = True
                        c["last_y"] = y_after
                        c["still"] = 0
                        c["phase"] = "UP"
                        return True
                    else:
                        c["tries"] += 1
                        if c["tries"] >= 5:
                            self._climb_end(False, "không bám được dây")
                            return False
                        c["phase"] = "ALIGN"
                        return True
                elif (
                    y_after <= exit_y_target + 2.2
                    or raw_after <= exit_raw_target + 2.2
                    or (c["floor0"] == 2 and (y_after < y_before - 2.2 or raw_after < raw_before - 2.2 or min_y_seen < y_before - 2.2))
                    or ((y_after < y_before - 5.0 or raw_after < raw_before - 5.0) and (time.time() - last_prog_t) >= 0.34)
                ):
                    c["moved"] = True
                    c["last_y"] = y_after
                    c["phase"] = "EXIT"
                elif y_after < y_before - 2.5 or raw_after < raw_before - 2.5:
                    c["moved"] = True
                    c["last_y"] = y_after
                    c["still"] = 0
                    c["phase"] = "UP"
                    return True
                else:
                    c["tries"] += 1
                    if c["tries"] >= 5:
                        self._climb_end(False, "không bám được dây")
                        return False
                    c["phase"] = "ALIGN"
                    return True
            else:
                self._climb_end(False, "chưa có tọa độ dây")
                return False

        if c["phase"] == "UP":
            # Nếu sau nhịp nhảy bám dây vừa rồi nhân vật vẫn đứng nguyên dưới mặt đất -> căn lại ngay, không đứng dưới đất giữ UP
            if not c["moved"] and py >= c["y0"] - 1.8:
                c["tries"] += 1
                if c["tries"] >= 5:
                    self._climb_end(False, "không bám được dây")
                    return False
                c["phase"] = "ALIGN"
                c["still"] = 0
                c["last_y"] = py
                return True
            # 1) RƠI khỏi dây (bị quái đánh văng / trượt): chấm vàng tụt xuống >3.5% -> leo lại từ đầu
            if py > c["last_y"] + 3.5:
                c["tries"] += 1
                self.add_log("WARN", f"⚠️ Rơi khỏi dây (y {c['last_y']:.0f}% -> {py:.0f}%) -> leo lại (lần {c['tries']})")
                if c["tries"] >= 6:
                    self._climb_end(False, "rơi khỏi dây quá nhiều lần")
                    return False
                c["phase"] = "ALIGN"
                c["moved"] = False
                c["still"] = 0
                c["last_y"] = py
                return True
            # 2) Tiến triển: chấm vàng đi lên (y giảm) so với lần trước; chỉ tính là đã leo thật sự khi cao hơn mặt sàn gốc >2.5%
            if py < c["last_y"] - 0.5:
                if py < c["y0"] - 2.5:
                    c["moved"] = True
                c["still"] = 0
            else:
                c["still"] += 1
            c["last_y"] = py
            # 3) Đã chạm cao độ đỉnh dây (`exit_y` hoặc `exit_raw_y` hoặc đã kịch đỉnh dây khi moved=True) -> chuyển sang EXIT ngay!
            exit_y_target = float(c["exit_y"]) if c.get("exit_y") else (c["y0"] - 16.0)
            exit_raw_target = float(c.get("exit_raw_y", exit_y_target))
            raw_now = self.player_pos.get("raw_y_pct", py)
            if (
                py <= exit_y_target + 1.0
                or raw_now <= exit_raw_target + 1.0
                or (c["moved"] and c["still"] >= 1 and (py <= exit_y_target + 4.5 or raw_now <= exit_raw_target + 4.5 or c["floor0"] == 2))
            ):
                c["phase"] = "EXIT"
            elif c["still"] >= 3:
                c["tries"] += 1
                if c["tries"] >= 5:
                    self._climb_end(False, "không bám được dây")
                    return False
                c["phase"] = "ALIGN"
                c["moved"] = False
                c["still"] = 0
                return True
            else:
                self.current_playbook = "LEO_DAY_LEN"
                self.last_move_time = time.time()
                self.hw.key_down("UP")
                try:
                    t_end = time.time() + min(1.20, float(c.get("up_sec", 1.15)))
                    while time.time() < t_end and self.running:
                        if self.player_pos.get("detected"):
                            yc = self.player_pos["y_pct"]
                            rc = self.player_pos.get("raw_y_pct", yc)
                            if yc <= exit_y_target or rc <= exit_raw_target:
                                time.sleep(0.05)
                                break
                        time.sleep(0.025)
                finally:
                    self.hw.key_up("UP")
                    time.sleep(0.05)
                    self.last_move_time = time.time()
                if self.player_pos.get("detected"):
                    yc = self.player_pos["y_pct"]
                    rc = self.player_pos.get("raw_y_pct", yc)
                    if yc <= exit_y_target + 1.5 or rc <= exit_raw_target + 1.5 or c["floor0"] == 2:
                        c["phase"] = "EXIT"
                return True

        if c["phase"] == "EXIT":
            side = c["exit_side"]
            if c.get("no_exit_jump"):
                # Dây nối xuyên thẳng lên mặt bục (Dây x=16.7%): tuyệt đối KHÔNG nhảy ở đỉnh dây, chỉ nhả UP và bước nhẹ sang phải trên mặt bục!
                self.current_playbook = f"LEO_THANG_LEN_BUC_{side}"
                self.hw.key_up("UP")
                time.sleep(0.04)
                self.hw.key_down(side)
                time.sleep(0.28)
                self.hw.key_up(side)
                self.last_move_time = time.time()
                c["phase"] = "VERIFY"
                c["verify_t0"] = time.time()
                c["top_y"] = self.player_pos.get("y_pct", py)
                return True
            if c.get("exit_tries", 0) == 0 and not c.get("dash_chain") and c.get("rope_key") not in self.exit_side_by_rope:
                room = self.minimap_room or {}
                if abs(room.get("LEFT", 0) - room.get("RIGHT", 0)) >= 3.0:
                    side = "LEFT" if room.get("LEFT", 0) > room.get("RIGHT", 0) else "RIGHT"
                    c["exit_side"] = side
                    self.add_log("INFO", f"🧭 Đỉnh dây: bục rộng hơn ở phía {side} (trái {room.get('LEFT')}% / phải {room.get('RIGHT')}%) -> nhảy {side}")
            chain = int(c.get("dash_chain", 2))
            self.current_playbook = f"NHAY_LEN_BUC_LUOT_CUOI_{side}_x{chain}"
            self.last_move_time = time.time()
            # Bước 1: Nhả UP ở đỉnh dây, giữ chặt hướng `side` + ALT -> E -> E (Flash Jump bay thẳng qua khoảng trống và giữ hướng cho tới khi chạm hẳn mặt bục!)
            self.hw.key_up("UP")
            time.sleep(0.035)
            self.hw.key_down(side)
            try:
                time.sleep(0.055)
                self.hw.key_tap(keys["jump"], 62)
                time.sleep(0.095)
                if keys.get("dash"):
                    self.hw.key_tap(keys["dash"], 50)
                    time.sleep(0.085)
                    self.hw.key_tap(keys["dash"], 45)
                time.sleep(0.46)
            finally:
                self.hw.key_up(side)
            time.sleep(0.035)
            # Bước 2: Nếu cấu hình dash_chain >= 2 mới phóng thêm ALT+E sau khi đáp; với dash_chain=1 (chuẩn 10 phút của anh Bin), bước 1 đã đáp gọn lên mặt bục!
            for _ in range(max(0, chain - 1)):
                self._dash(side)
            self.last_move_time = time.time()
            c["phase"] = "VERIFY"
            c["verify_t0"] = time.time()
            c["top_y"] = self.player_pos.get("y_pct", py)
            return True

        if c["phase"] == "VERIFY":
            # Chờ nhân vật đứng yên hẳn (đã đáp xuống bục hoặc rơi lại đất) rồi mới kết luận - tránh đọc giữa lúc đang nhảy
            self.current_playbook = "CHO_DAP_XUONG_BUC"
            settled = now - self.pos_still_since >= (0.20 if c.get("no_exit_jump") else 0.32)
            if not settled and now - c["verify_t0"] < 2.2:
                time.sleep(0.12)
                return True
            px_now = self.player_pos["x_pct"] if self.player_pos.get("detected") else 50.0
            py_now = self.player_pos["y_pct"] if self.player_pos.get("detected") else py
            raw_now = self.player_pos.get("raw_y_pct", py_now) if self.player_pos.get("detected") else py_now
            fl = self._floor_of_y(py_now, px_now)
            side = c["exit_side"]
            tr = c.get("target_rope")
            gx = float(tr["x"]) if tr else float(self.last_grab_x or px_now)
            off_rope = True if c.get("no_exit_jump") else ((px_now <= gx - 1.4) if side == "LEFT" else (px_now >= gx + 1.4))
            is_t1_pit_rope = bool(tr and tr.get("from_floor") == 1 and tr.get("to_floor") == 1)
            if is_t1_pit_rope and (px_now <= 78.2 or raw_now <= 89.5):
                self.patrol_dir = "LEFT"
                self._climb_end(True, "(Đã leo khỏi Hố Phải T1 lên sàn chính T1)")
                return True
            if fl != c["floor0"] and (py_now < c["y0"] - 2.2 or fl > c["floor0"]) and off_rope:
                self.exit_side_pref = side      # nhớ phía nhảy đúng cho các lần leo sau
                self.patrol_dir = side
                if c.get("rope_key") is not None:
                    self.exit_side_by_rope[c["rope_key"]] = side
                self._climb_end(True, f"(Tầng {c['floor0']} -> {fl}, bay {side} tới cuối bục)")
                return True
            c["exit_tries"] += 1
            if c["exit_tries"] >= 4:
                self._climb_end(False, "nhảy khỏi dây không lên được bục")
                return False
            if py_now < c["y0"] - 5.0 and abs(px_now - gx) <= 1.8:
                # Vẫn đang treo gần đỉnh dây -> leo kịch đỉnh rồi nhảy EXIT lại ngay, không cần căn lại từ đất
                self.add_log("WARN", f"⚠️ Chưa tách khỏi đỉnh dây (x={px_now:.1f}%) -> nhảy {side} lại (lần {c['exit_tries']})")
                exit_y_target = float(c.get("exit_y", c["y0"] - 16.0))
                c["phase"] = "EXIT" if py_now <= exit_y_target + 1.5 else "UP"
                return True
            self.add_log("WARN", f"⚠️ Nhảy {side} chưa lên được bục mới -> căn dây leo lại (lần {c['exit_tries']})")
            c["tries"] = c.get("tries", 0) + 1
            c["phase"] = "ALIGN"
            c["moved"] = False
            c["still"] = 0
            return True
        return False

    def _drop_off_platform(self, side: str, target_drop_x: float, px: float, tier: int):
        """Di chuyển tới đúng tọa độ mép rơi `target_drop_x` của anh Bin rồi bước/nhảy qua mép xuống tầng dưới."""
        keys = self.config["keys"]
        dist_to_drop = (px - target_drop_x) if side == "LEFT" else (target_drop_x - px)
        if self.transit_tries == 0:
            self.add_log("INFO", f"⏬ Đã dọn sạch quái Tầng {tier} -> di chuyển {side} tới mép x={target_drop_x:.1f}% để xuống Tầng {max(1, tier - 1)}")
        self.transit_tries += 1
        self.current_playbook = f"DI_XUONG_TANG_{tier - 1}_{side}_x{target_drop_x:.1f}"
        if dist_to_drop > 9.0:
            self._dash(side)
        elif dist_to_drop > 3.2:
            self._walk(side, min(0.55, max(0.22, dist_to_drop * 0.088)), allow_edge=True, stop_on_mob=True)
        else:
            self.last_move_time = time.time()
            self.hw.key_down(side)
            try:
                time.sleep(0.22)
                self.hw.key_tap(keys["jump"], 52)
                time.sleep(0.42)
            finally:
                self.hw.key_up(side)
                self.last_move_time = time.time()
            time.sleep(0.25)

    def _vertical_cycle_step(self, prof: dict, plat: dict, px: float, th: dict, now: float, force_dir: str | None = None, side_hint: str | None = None) -> bool:
        """
        Chạy vòng tầng theo ĐÚNG 100% LỘ TRÌNH 10 PHÚT ĐÁNH TAY CỦA ANH BIN (5703 mẫu Vision):
        - T1 (x=7..77%) -> Leo Dây x=49.5% (RIGHT) lên T2 Phải
        - T2 Phải (x=50..90%) -> Leo Dây x=67.7% (LEFT) lên T3
        - T3 (quét trái 63%->12%) -> Rơi LEFT tại x=11.3% xuống T2 Trái
        - T2 Trái (x=6..32%) -> Leo Dây x=16.7% (RIGHT) lên T3 Trái
        - T3 Trái (x=18..32%) -> Leo Dây x=31.6% (LEFT) lên T4 Trái
        - T4 Trái (x=6..38%) -> Rơi RIGHT tại x=40.5% xuống T3 Giữa
        - T3 Giữa (x=40..58%) -> Leo Dây x=58.1% (RIGHT) lên T4 Phải
        - T4 Phải (x=58..95%) -> Rơi LEFT tại x=56.8% xuống T3 Giữa
        - T3 Giữa (x=56..64%) -> Rơi RIGHT tại x=64.9% xuống T2 Phải
        - T2 Phải (quét 65->94->42%) -> Rơi LEFT tại x=41.0% xuống T1 (khép kín vòng tuần hoàn!)
        """
        py = self.player_pos["y_pct"]
        raw_y = self.player_pos.get("raw_y_pct", py)
        tier = self._update_tier_cur(py, px, now)

        # Nếu đang ở Tầng 1 mà lọt xuống Hố Phải (px >= 78.2%, raw_y >= 91.0%) và xung quanh không còn quái gần -> leo Dây Hố Phải x=80.1% lên sàn T1 ngay
        if tier == 1 and px >= 78.2 and raw_y >= 91.0:
            if not any(m_.get("same_floor") and m_["dist_px"] <= 380 for m_ in self.screen_monsters):
                if not self.climb:
                    self._climb_begin(1)
                return self._climb_tick()

        idle = min(float(th.get("no_mob_dwell_sec", 2.5)), 3.2)
        if force_dir is None:
            # 1) Nếu vẫn còn bất kỳ quái nào cùng tầng trên màn hình -> tuyệt đối KHÔNG chuyển tầng, ở lại đánh hết!
            if any(m_.get("same_floor") and m_["dist_px"] <= 820 for m_ in self.screen_monsters):
                return False
            # 2) Kiểm tra đã đi quét hết cả 2 phía Trái & Phải của tầng hiện tại chưa (tối đa 28s)
            if (now - self.tier_since) < 28.0:
                sweep_dir, req_lo, req_hi = self._get_floor_sweep_dir(tier, px)
                if sweep_dir is not None:
                    room_sw = (self.minimap_room or {}).get(sweep_dir, 99.0)
                    if room_sw >= 3.2:
                        self.patrol_dir = sweep_dir
                        self.current_playbook = f"QUET_SACH_TANG_{tier}_{sweep_dir} ({self.floor_min_x:.0f}%..{self.floor_max_x:.0f}%)"
                        dashed = self._move_fast(sweep_dir, 420, random.uniform(0.42, 0.65), stop_on_mob=True)
                        if (
                            dashed
                            and (self.minimap_room or {}).get(sweep_dir, 99.0) >= 13.5
                            and not any(m_.get("same_floor") and m_["dist_px"] <= 680 for m_ in self.screen_monsters)
                        ):
                            self._dash(sweep_dir, fast_retreat=True)
                        return True
                    else:
                        # Đã chạm mép thực tế của bục ở hướng đó -> đánh dấu đã quét xong hướng đó
                        if sweep_dir == "LEFT":
                            self.floor_min_x = min(self.floor_min_x, req_lo)
                        else:
                            self.floor_max_x = max(self.floor_max_x, req_hi)
            # 3) Sau khi đã quét đủ 2 đầu bục và không còn quái cùng tầng trên màn hình: chuyển ngay sang dây leo / mép rơi của bước tiếp theo (không để TUAN_TRA phóng ngược ra xa dây!)
            if (now - self.last_mob_seen) < 0.18 or (now - self.tier_since) < 0.7:
                return True

        # Thực thi đúng lộ trình 10 bước của anh Bin trên 폐광3:
        if self.config.get("active_map") == "ham_mo_3" and force_dir is None:
            if tier == 1:
                self.t4_sides_done.clear()
                self.t2_left_done = False
                self.t2_right_climbed = False
                self.cycle_dir = "UP"
                if not self.climb:
                    if now < self.climb_cooldown_until:
                        return False
                    self._climb_begin(1)
                return self._climb_tick()

            if tier == 2:
                if px < 33.5 and raw_y <= 64.5 and len(self.t4_sides_done) < 2:
                    # Đang ở T2 Trái -> sau khi quét sạch T2 Trái thì leo thẳng Dây x=16.7% lên T3 Trái
                    self.t2_left_done = True
                    self.cycle_dir = "UP"
                    if not self.climb:
                        if now < self.climb_cooldown_until:
                            return False
                        self._climb_begin(2)
                    return self._climb_tick()
                else:
                    # Đang ở T2 Phải: nếu chưa đi đủ 2 bên T4 -> leo Dây x=67.7% (LEFT) lên T3; chỉ khi đã đi xong cả T4 Trái & Phải mới đi LEFT xuống cầu thang x=34.0% về T1
                    if len(self.t4_sides_done) < 2:
                        self.cycle_dir = "UP"
                        if not self.climb:
                            if now < self.climb_cooldown_until:
                                return False
                            self._climb_begin(2)
                        return self._climb_tick()
                    else:
                        self.cycle_dir = "DOWN"
                        self._drop_off_platform("LEFT", 34.0, px, 2)
                        return True

            if tier == 3:
                if not getattr(self, "t2_left_done", False):
                    # Vừa từ T2 Phải leo lên T3 -> quét sang trái rồi rơi LEFT tại x=11.3% xuống T2 Trái
                    self.cycle_dir = "DOWN"
                    self._drop_off_platform("LEFT", 11.3, px, 3)
                    return True
                elif "LEFT" not in self.t4_sides_done or "RIGHT" not in self.t4_sides_done:
                    # Đã xong T2 Trái -> leo Dây x=31.6% lên T4 Trái, sau đó leo Dây x=58.1% lên T4 Phải
                    self.cycle_dir = "UP"
                    if not self.climb:
                        if now < self.climb_cooldown_until:
                            return False
                        self._climb_begin(3)
                    return self._climb_tick()
                else:
                    # Đã dọn sạch cả T4 Trái và T4 Phải -> đi sang phải tới x=64.9% rơi xuống T2 Phải
                    self.cycle_dir = "DOWN"
                    self._drop_off_platform("RIGHT", 64.9, px, 3)
                    return True

            if tier >= 4:
                if px < 45.0:
                    # Đang ở T4 Trái -> đánh dấu xong LEFT, rơi RIGHT tại x=40.5% xuống T3 Giữa
                    self.t4_sides_done.add("LEFT")
                    self._drop_off_platform("RIGHT", 40.5, px, 4)
                    return True
                else:
                    # Đang ở T4 Phải -> đánh dấu xong RIGHT (và t2_left_done=True), rơi LEFT tại x=56.8% xuống T3 Giữa
                    self.t4_sides_done.add("RIGHT")
                    self.t2_left_done = True
                    self._drop_off_platform("LEFT", 56.8, px, 4)
                    return True

        if force_dir in ("UP", "DOWN"):
            self.cycle_dir = force_dir
        elif tier >= 4:
            cur_t4_side = "RIGHT" if px >= 45.0 else "LEFT"
            self.t4_sides_done.add(cur_t4_side)
            if len(self.t4_sides_done) < 2:
                self.cycle_dir = "UP"
            else:
                self.cycle_dir = "DOWN"
        elif tier <= 1:
            self.t4_sides_done.clear()
            self.cycle_dir = "UP"
        if self.cycle_dir == "UP" and self.climb_fail_streak >= 3:
            self.cycle_dir = "DOWN"
            self.climb_fail_streak = 0
            self.add_log("WARN", "⚠️ Leo dây thất bại 3 lần -> đi xuống tầng dưới thay thế")

        if self.cycle_dir == "UP" and tier < 4:
            if not self.climb:
                if now < self.climb_cooldown_until:
                    return False            # vừa leo thất bại: cày/đi tuần tiếp rồi mới thử lại
                self._climb_begin(tier)
            return self._climb_tick()

        # DOWN: Đã dọn sạch quái ở tầng hiện tại -> đi tới mép rơi của bục để xuống tầng dưới cày tiếp (theo đúng hướng rơi của anh Bin)
        room = self.minimap_room or {}
        left, right = room.get("LEFT", 50.0), room.get("RIGHT", 50.0)
        if tier == 4:
            side = "RIGHT" if px < 45.0 else "LEFT"
        elif tier == 3:
            side = "RIGHT"
        elif tier == 2:
            side = "LEFT" if px >= 38.0 else "RIGHT"
        elif plat and plat.get("drop_dir") in ("LEFT", "RIGHT"):
            side = plat["drop_dir"]
        elif side_hint in ("LEFT", "RIGHT"):
            side = side_hint
        else:
            side = "LEFT" if left < right else "RIGHT"
        edge_room = left if side == "LEFT" else right
        if self.transit_tries == 0:
            self.add_log("INFO", f"⏬ Đã dọn sạch quái Tầng {tier} -> di chuyển sang {side} để xuống Tầng {max(1, tier - 1)}")
        self.transit_tries += 1
        self.current_playbook = f"DI_XUONG_TANG_{tier - 1}_{side}"
        if edge_room > 3.5:
            self._travel(side, edge_room)
        else:
            self._walk(side, 1.0, allow_edge=True)
            time.sleep(random.uniform(0.6, 0.9))
        return True

    def _execute_patrol_step(self):
        keys = self.config["keys"]
        th = self.config["thresholds"]
        prof = self.get_active_profile()
        now = time.time()

        # 0. Nếu đang có Captcha: dừng mọi thao tác phím cho đến khi giải xong
        if self.captcha_detected:
            self.hw.release_all()
            self.current_playbook = "CANH_BAO_CAPTCHA_BIP_BIP"
            time.sleep(0.25)
            return

        # Nếu đang ở màn hình đăng nhập / chuyển kênh / tải map (không thấy cả chấm vàng minimap lẫn nhân vật): tạm nghỉ gõ phím
        if not self.player_pos.get("detected") and not self.player_screen.get("detected"):
            self.hw.release_all()
            self.current_playbook = "CHO_VAO_MAP"
            time.sleep(0.35)
            return

        # 1. Buff định kỳ (nếu người dùng có đặt phím)
        buff_keys = [keys.get("buff_1", "").strip(), keys.get("buff_2", "").strip()]
        buff_keys = [k for k in buff_keys if k]
        if buff_keys and now - self.last_buff_time > float(th["buff_interval_sec"]) + random.uniform(-8, 15):
            self.hw.release_all()
            time.sleep(random.uniform(0.25, 0.45))
            for k in buff_keys:
                self.hw.key_tap(k, 80)
                time.sleep(random.uniform(0.55, 0.85))
            self.last_buff_time = now
            self.add_log("INFO", "✨ Đã tự động Buff kỹ năng định kỳ")
            return

        # 2. Nghỉ ngắn tự nhiên như người thật
        if now >= self.next_micro_afk_time:
            self.hw.release_all()
            pause_s = random.uniform(4.5, 8.5)
            self.current_playbook = "MICRO_AFK_HUMAN_PAUSE"
            self.add_log("INFO", f"☕ Nghỉ Micro-AFK tự nhiên ({pause_s:.1f}s)")
            time.sleep(pause_s)
            self.next_micro_afk_time = time.time() + random.uniform(540, 980)
            return

        # 3. Xác định bục đang đứng & biên an toàn (safe_min_x, safe_max_x)
        safe_min_x, safe_max_x, current_plat = self._get_current_safe_bounds()
        px = self.player_pos["x_pct"]
        py = self.player_pos["y_pct"]
        min_px = float(th.get("min_attack_dist_px", 165))
        max_px = float(th.get("max_attack_dist_px", 430))
        has_same_floor_mob = any(m_.get("same_floor") and m_["dist_px"] <= 680 for m_ in self.screen_monsters)
        if has_same_floor_mob:
            self.last_mob_seen = now

        # 3a. ĐANG TRONG QUÁ TRÌNH LEO DÂY:
        #     Khi tầng hiện tại đã được xác nhận sạch quái và bắt đầu chạy tới tọa độ dây (`self.climb`),
        #     đi thẳng tới tọa độ dây đã nhớ và leo lên tầng mới luôn, không bị quái hồi sinh làm hủy leo dây giữa chừng!
        self._focus_game_window()
        if self.climb:
            if (
                self.climb.get("phase") == "ALIGN"
                and any(
                    m_.get("same_floor")
                    and not m_.get("ghost")
                    and ((str(m_.get("type", "")).startswith("FLY") and -95 <= m_.get("dy", 0) <= 45) or (-48 <= m_.get("dy", 0) <= 38))
                    and m_["dist_px"] <= 360
                    for m_ in self.screen_monsters
                )
            ):
                self.add_log("INFO", "⚔️ Phát hiện còn Dơi/Quái cùng tầng trong tầm đánh trên đường ra dây -> dừng leo, hạ gục hết trước!")
                self.climb = None
                self.last_mob_seen = now
            elif self._climb_tick():
                return

        # 3b. ĐANG BÁM DÂY: xử lý riêng (trên dây không bước ngang / không ném skill được)
        rope = self._on_rope(prof)
        if rope is not None:
            self._rope_step(rope, px)
            return
        self.rope_tries = 0

        # 3c. CẬP NHẬT TẦNG HIỆN TẠI (VERTICAL_CYCLE):
        #     Không chuyển tầng theo đồng hồ đếm giờ khi vẫn còn quái; chỉ ghi nhận khi nhân vật vừa đặt chân sang tầng mới.
        farm_mode = prof.get("farm_mode", "VERTICAL_CYCLE")
        if farm_mode == "VERTICAL_CYCLE" and self.player_pos["detected"]:
            self._update_tier_cur(py, px, now)

        # 4. QUÁI TRÊN MÀN HÌNH: khóa 1 con, đánh cho đến khi nó biến mất mới sang con khác.
        #    ALT+E CHỈ dùng khi quái ÁP SÁT (không xả được W): lướt ra xa rồi quay lại ném.
        #    Còn lại: quái ở tầm thì đứng ném; quái xa thì ĐI BỘ lại gần (không dùng ALT+E).
        if any(m_.get("same_floor") and m_["dist_px"] <= 680 for m_ in self.screen_monsters):
            self.last_mob_seen = now          # chỉ tính quái CÙNG TẦNG: hết quái tầng này là leo dây lên tầng trên ngay
        target = self._select_target(self.screen_monsters, now)
        if target is not None:
            self.last_mob_seen = now
            self.ghost_streak = 0
            dx_px = target["dx"]
            dist_px = target["dist_px"]
            mob_dir = "RIGHT" if dx_px >= 0 else "LEFT"
            self.last_mob_dx = dx_px
            self.last_mob_time = now

            is_fly = str(target.get("type", "")).startswith("FLY")
            if target.get("ghost"):
                self.current_playbook = f"XA_W_LIEN_TUC_{mob_dir}"
                self._throw_toward(mob_dir, 4)
                return

            if target["same_floor"]:
                dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
                is_mage = (dash_mode in ("TELEPORT", "AUTO"))
                if is_mage:
                    min_px_eff = 0.0
                    max_px_eff = max(140.0, min(220.0, float(max_px)))
                    can_retreat = False
                else:
                    min_px_eff = max(120.0, float(min_px))
                    dy_abs = abs(float(target.get("dy", 0)))
                    slope_shorten = max(0.0, (dy_abs - 18.0) * 2.4) if not is_fly else 0.0
                    max_px_eff = max(235.0, min(365.0, float(max_px)) - slope_shorten)
                    can_retreat = (now >= self.retreat_block_until)
                tgt_px = max(min_px_eff + 10.0, 135.0)
                if not is_mage and dist_px < min_px_eff and -52 <= target.get("dy", 0) <= 42 and can_retreat:
                    self.retreating = True
                elif dist_px >= tgt_px or target.get("dy", 0) < -52 or target.get("dy", 0) > 42:
                    self.retreating = False
                    self.retreat_count = 0
                if self.retreating and self.retreat_count >= 2 and dist_px < self.last_retreat_dist + 25:
                    self.retreat_count = 99
                if not is_mage and self.retreating and self.retreat_count < 2:
                    # Tìm KHOẢNG TRỐNG SẠCH QUÁI tốt nhất trên bục hiện tại (1 hoặc 2 nhịp ALT+E) để xả W liên tục
                    retreat_dir, dash_steps = self._find_open_space_retreat(mob_dir, px, safe_min_x, safe_max_x)
                    room_r = (self.minimap_room or {}).get(retreat_dir, 99.0)
                    if room_r < 10.8:
                        other_dir = "LEFT" if retreat_dir == "RIGHT" else "RIGHT"
                        if (self.minimap_room or {}).get(other_dir, 0.0) >= 11.5:
                            retreat_dir = other_dir
                            room_r = (self.minimap_room or {}).get(other_dir, 99.0)
                            dash_steps = 1
                    if room_r < 10.8:
                        self.retreating = False
                        self.retreat_count = 0
                        self.retreat_block_until = now + 1.5
                        self.add_log("INFO", f"🛑 Không lùi được {retreat_dir} (bục còn {room_r:.0f}% < 10.8%) -> đứng xả W, tránh rơi bục")
                    else:
                        self.last_retreat_time = now
                        self.retreat_count += dash_steps
                        self.last_retreat_dist = dist_px
                        self.last_retreat_dir = retreat_dir
                        away_dir = "LEFT" if mob_dir == "RIGHT" else "RIGHT"
                        expected_shoot_dir = mob_dir if retreat_dir == away_dir else away_dir
                        self.current_playbook = f"TIM_KHOANG_TRONG_ALT_E_{retreat_dir}_x{dash_steps} ({dist_px}px)"
                        self.add_log("INFO", f"⚡ Quái áp sát {dist_px}px ({mob_dir}) -> ALT+E x{dash_steps} sang {retreat_dir} tìm khoảng trống xả W")
                        px_before_dash = px
                        for step_i in range(dash_steps):
                            if step_i > 0 and (self.minimap_room or {}).get(retreat_dir, 99.0) < 12.0:
                                break
                            self._dash(retreat_dir, fast_retreat=True)
                        # Chờ khung hình mới (~18ms) sau khi đáp xuống khoảng trống rồi xoay mặt xả W liên thanh ngay lập tức!
                        self._wait_fresh_frame()
                        px_after_dash = self.player_pos.get("x_pct", px_before_dash)
                        if abs(px_after_dash - px_before_dash) < 1.2:
                            self.last_retreat_stuck_dir = retreat_dir
                            self.last_retreat_stuck_time = time.time()
                            self.retreat_block_until = time.time() + 1.4
                        else:
                            self.last_retreat_stuck_dir = None
                        same_after = [m_ for m_ in self.screen_monsters if m_.get("same_floor") and not m_.get("ghost")]
                        if same_after:
                            near_m = same_after[0]
                            shoot_dir = "RIGHT" if near_m["dx"] >= 0 else "LEFT"
                        else:
                            shoot_dir = expected_shoot_dir
                        self.retreating = False
                        self.retreat_count = 0
                        self._throw_toward(shoot_dir, 8)
                        return
                if self.retreating:
                    self.retreating = False
                    self.retreat_count = 0
                    self.retreat_block_until = now + 1.2
                    self.add_log("WARN", f"⚠️ Lùi 2 nhịp vẫn còn quái gần ({dist_px}px) -> xả W 1.2s rồi lùi tiếp")
                if dist_px <= max_px_eff:
                    self.current_playbook = f"XA_W_LIEN_TUC_{mob_dir} ({dist_px}px)"
                    self._throw_toward(mob_dir, 3 if is_mage else 8)
                    return
                # Quái xa (> max_px_eff): đi bộ/lướt lại gần vào đúng tâm tầm ngọt rồi xả W ngay lập tức
                room_m = (self.minimap_room or {}).get(mob_dir, 99.0)
                gap_ok = dist_px <= 700 and abs(target["dy"]) <= 90
                if room_m < 2.5:
                    if gap_ok and now - self.last_gap_jump > 2.5:
                        self.last_gap_jump = now
                        self.current_playbook = f"NHAY_QUA_BUC_BAY_CUOI_{mob_dir} ({dist_px}px)"
                        self.add_log("INFO", f"🦘 Hết bục phía {mob_dir}, quái ở bục bên kia ({dist_px}px) -> ALT+E bay tới cuối bục bên kia")
                        self._dash(mob_dir)
                        for _ in range(2):
                            if (self.minimap_room or {}).get(mob_dir, 99.0) < 12.0:
                                break
                            self._dash(mob_dir)
                    else:
                        self.current_playbook = f"SAT_MEP_BUC_NEM_W_{mob_dir}"
                        self._throw_toward(mob_dir, 3 if is_mage else 8)
                else:
                    self.current_playbook = f"DI_LAI_GAN_QUAI_{mob_dir} ({dist_px}px)"
                    sweet_spot = 110.0 if is_mage else 275.0
                    self._move_fast(mob_dir, max(45.0, dist_px - sweet_spot), random.uniform(0.18, 0.34), stop_on_mob=True)
                    if any(
                        m_.get("same_floor") and min_px <= m_["dist_px"] <= max_px_eff + 25
                        for m_ in self.screen_monsters
                    ):
                        self._throw_toward(mob_dir, 3 if is_mage else 8)
                return

            # Quái đang khóa nằm ở TẦNG KHÁC (đã nhảy sang bục khác / rơi / bay lên): đuổi theo
            if (
                prof.get("farm_mode") == "VERTICAL_CYCLE"
                and self.player_pos["detected"]
                and target["dist_px"] < 760
                and now - self.last_chase_time > 1.0
                # đã ở tầng cày (>=2): KHÔNG đuổi quái ở tầng cao hơn (dây phía trên khó thoát), chỉ đuổi xuống thấp
                and not (target["dy"] <= 0 and self._floor_of_y(py, px) >= 2)
            ):
                chase_dir = "DOWN" if target["dy"] > 0 else "UP"
                self.last_chase_time = now
                self.current_playbook = f"DUOI_QUAI_{chase_dir}_dy={target['dy']:+d}"
                if self._vertical_cycle_step(prof, current_plat, px, th, now, force_dir=chase_dir, side_hint=mob_dir):
                    return

        # 5. ƯU TIÊN SỐ 2: Nếu nhân vật đang bị kẹt trên Đảo Nhỏ (như Đảo Giữa T2 trong ảnh) mà không có quái cùng tầng
        farm_mode = prof.get("farm_mode", "VERTICAL_CYCLE")
        if (
            self.player_pos["detected"]
            and current_plat
            and current_plat.get("narrow", False)
            and farm_mode in ("VERTICAL_CYCLE", "AUTO_FULL_MAP", "RIGHT_LONG_PLAT", "BOTTOM_FLOOR")
            and th.get("auto_escape_island", True)
        ):
            # Phóng ALT + E sang PHẢI để nhảy khỏi Đảo Giữa / Bục Hẹp sang Bục Phải Dài hoặc Tầng Đáy Dài
            escape_dir = "RIGHT" if px < 55.0 else "LEFT"
            self.current_playbook = f"THOAT_DAO_NHO_SANG_BAI_CHINH_{escape_dir}"
            self._walk(escape_dir, random.uniform(0.55, 0.85), stop_on_mob=True)
            return

        # 5b. CHẠY VÒNG TẦNG: hết giờ cày / hết quái -> leo lên hoặc nhảy xuống tầng kế tiếp
        if (
            farm_mode == "VERTICAL_CYCLE"
            and self.player_pos["detected"]
        ):
            if self._vertical_cycle_step(prof, current_plat, px, th, now):
                return

        # 6. ƯU TIÊN SỐ 3: Nếu người dùng chọn khóa riêng [Bục Phải Dài] mà nhân vật đang ở dưới Tầng Đáy -> Di chuyển/nhảy lên
        if self.player_pos["detected"] and farm_mode == "RIGHT_LONG_PLAT" and py > 52.0:
            # Đang ở dưới đất trong khi muốn cày trên Bục Phải Dài (X: 56..88, Y: 38.6)
            target_rope_x = 57.8 if abs(px - 57.8) <= abs(px - 75.5) else 75.5
            move_dir = "RIGHT" if px < target_rope_x else "LEFT"
            self.current_playbook = f"TIM_DAY_LEO_LEN_BUC_PHAI ({move_dir})"
            self._travel(move_dir, abs(px - target_rope_x))
            return

        # 7. TUẦN TRA QUÉT LIÊN TỤC: đi một hướng cho tới khi hết bục hoặc gặp quái vào tầm là xả W ngay
        room_now = self.minimap_room or {}
        if room_now.get(self.patrol_dir, 99.0) < 3.0:
            self.patrol_dir = "LEFT" if self.patrol_dir == "RIGHT" else "RIGHT"
        self.current_playbook = f"TUAN_TRA_{self.patrol_dir}"
        self._move_fast(self.patrol_dir, 400, random.uniform(0.55, 0.85), stop_on_mob=True)
        dash_mode = str(self.config.get("thresholds", {}).get("dash_mode", "TELEPORT")).upper()
        if dash_mode in ("TELEPORT", "AUTO"):
            self._throw_toward(self.patrol_dir, 2)

        loot = keys.get("loot", "").strip()
        if loot:
            self.hw.key_tap(loot, 45)

    def _hotkey_loop(self):
        """Luồng lắng nghe phím tắt toàn cục (F1 = Chạy Auto, F2 = Dừng Auto) trực tiếp trên Windows."""
        u32 = ctypes.windll.user32
        vk_map = {
            "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF, "\\": 0xDC,
            "-": 0xBD, "=": 0xBB, "`": 0xC0, "PAUSE": 0x13, "SCROLLLOCK": 0x91, "INSERT": 0x2D, "DELETE": 0x2E,
            "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "NUM+": 0x6B, "NUM-": 0x6D,
        }
        for i in range(1, 13):
            vk_map[f"F{i}"] = 0x6F + i
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
            vk_map[ch] = ord(ch)
        down = {"start": False, "stop": False}
        while True:
            try:
                hks = self.config.get("hotkeys", {"start": "F1", "stop": "F2"})
                for act in ("start", "stop"):
                    kname = str(hks.get(act, "F1" if act == "start" else "F2")).strip().upper()
                    vk = vk_map.get(kname)
                    if not vk:
                        continue
                    pressed = bool(u32.GetAsyncKeyState(vk) & 0x8000)
                    if pressed and not down[act]:
                        if act == "start":
                            if not self.running:
                                self.start_auto("hotkey")
                                try:
                                    winsound.Beep(1500, 120)
                                except Exception:
                                    pass
                            else:
                                self.stop_auto("hotkey")
                                try:
                                    winsound.Beep(500, 220)
                                except Exception:
                                    pass
                        else:
                            self.stop_auto("hotkey")
                            try:
                                winsound.Beep(500, 220)
                            except Exception:
                                pass
                    down[act] = pressed
            except Exception:
                pass
            time.sleep(0.025)

    def _vision_loop(self):
        """Luồng chụp màn hình & nhận diện phương hướng quái độc lập ~55 FPS để phản xạ W và ALT+E tức thì."""
        while True:
            try:
                frame = self.grab_frame()
                if frame is not None:
                    with self.frame_lock:
                        self.latest_frame_bgr = frame
                    self._process_vision_on_frame(frame)
                else:
                    pending = None
                    with self.frame_lock:
                        if getattr(self, "_pending_browser_frame", None) is not None:
                            pending = self._pending_browser_frame
                            self._pending_browser_frame = None
                    if pending is not None:
                        self._process_vision_on_frame(pending)
            except Exception:
                pass
            time.sleep(0.005)

    def _main_loop(self):
        while True:
            if self.running and not self.paused_by_radar:
                now = time.time()
                if now < self.start_delay_until:
                    time.sleep(0.05)
                elif not self.has_live_frame():
                    # Không có hình game trực tiếp -> KHÔNG gửi phím mù
                    self.hw.release_all()
                    if now - self.last_nolive_warn > 10.0:
                        self.last_nolive_warn = now
                        self.add_log("WARN", "⏸️ Đang tìm cửa sổ game MapleStory trên Windows...")
                    time.sleep(0.25)
                else:
                    self._wait_fresh_frame()
                    self.last_step_start = time.time()
                    # Chống "đứng hình": quá 3.5s không gửi lệnh nào -> đi tuần ngắn để thoát trạng thái kẹt
                    if self.hw.total_commands_sent != self.cmd_mark[0]:
                        self.cmd_mark = (self.hw.total_commands_sent, time.time())
                    elif time.time() - self.cmd_mark[1] > 3.5:
                        self.add_log("WARN", f"⚠️ Đứng yên >3.5s (kịch bản: {self.current_playbook}) -> đi tuần để thoát kẹt")
                        self.in_auto_step = True
                        try:
                            self._walk(self.patrol_dir, 0.55, stop_on_mob=True)
                            self.patrol_dir = "LEFT" if self.patrol_dir == "RIGHT" else "RIGHT"
                        finally:
                            self.in_auto_step = False
                        self.cmd_mark = (self.hw.total_commands_sent, time.time())
                    self.in_auto_step = True
                    try:
                        self._execute_patrol_step()
                    finally:
                        self.in_auto_step = False
                        self.last_step_end = time.time()
            else:
                time.sleep(0.10)

    # ----------------------------------------------------------------- preview
    def get_annotated_preview_jpeg(self) -> bytes:
        now_p = time.time()
        if (
            getattr(self, "_cached_preview_bytes", None)
            and (now_p - getattr(self, "_cached_preview_time", 0.0)) < 0.022
        ):
            return self._cached_preview_bytes
        with self.frame_lock:
            if self.latest_frame_bgr is None:
                img = np.zeros((320, 680, 3), dtype=np.uint8)
                img[:] = (22, 30, 48)
                cv2.putText(img, "MACH LEONARDO R3: DA SAN SANG", (150, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (52, 211, 153), 2)
                cv2.putText(img, "Dang tu dong chup man hinh game tren Windows...", (95, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (253, 224, 71), 2)
                cv2.putText(img, "Mat Than AI chup truc tiep 100% tu Windows OS!", (110, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (253, 224, 71), 2)
                _, buf = cv2.imencode(".jpg", img)
                return buf.tobytes()
            vis = self.latest_frame_bgr.copy()
        self.preview_snapshot = vis.copy()

        tw, th = vis.shape[1], vis.shape[0]
        sx, sy = tw / REF_WIDTH, th / REF_HEIGHT

        # 1. Vẽ khung MINIMAP & CAPTCHA_GRID
        mm = self.scaled_roi("minimap_roi")
        mx, my, mw, mh = mm["x"], mm["y"], mm["w"], mm["h"]
        cv2.rectangle(vis, (mx, my), (mx + mw, my + mh), (0, 255, 0), 2)
        cv2.putText(vis, _ascii_label("MINIMAP " + str(self.get_active_profile().get("name", "")).split(" (")[0]), (mx, max(15, my - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 0), 2)

        # 2. Vẽ Bục đứng (Cyan), Dây leo (Orange), Vùng cày (Green) & Hố cấm (Red) trên Minimap
        prof = self.get_active_profile()
        for p in prof.get("platforms", []):
            px1 = mx + int(p["x1"] / 100.0 * mw)
            px2 = mx + int(p["x2"] / 100.0 * mw)
            color = (0, 215, 255) if p.get("narrow") else (255, 255, 0)
            if "y_left" in p and "y_right" in p:
                cv2.line(vis, (px1, my + int(p["y_left"] / 100.0 * mh)), (px2, my + int(p["y_right"] / 100.0 * mh)), color, 2)
            else:
                py = my + int(p["y"] / 100.0 * mh)
                cv2.line(vis, (px1, py), (px2, py), color, 2)

        for rp in prof.get("ropes", []):
            rx = mx + int(rp["x"] / 100.0 * mw)
            ry1 = my + int(rp["y_top"] / 100.0 * mh)
            ry2 = my + int(rp["y_bot"] / 100.0 * mh)
            cv2.line(vis, (rx, ry1), (rx, ry2), (0, 165, 255), 2)

        fz = prof.get("farm_zone")
        if fz:
            fx1, fy1 = mx + int(fz["x1"] / 100.0 * mw), my + int(fz["y1"] / 100.0 * mh)
            fx2, fy2 = mx + int(fz["x2"] / 100.0 * mw), my + int(fz["y2"] / 100.0 * mh)
            cv2.rectangle(vis, (fx1, fy1), (fx2, fy2), (0, 255, 120), 2)

        for ob in prof.get("obstacles", []):
            ox1, oy1 = mx + int(ob["x1"] / 100.0 * mw), my + int(ob["y1"] / 100.0 * mh)
            ox2, oy2 = mx + int(ob["x2"] / 100.0 * mw), my + int(ob["y2"] / 100.0 * mh)
            cv2.rectangle(vis, (ox1, oy1), (ox2, oy2), (0, 0, 255), 2)

        # Đánh dấu chấm vàng nhân vật trên Minimap
        if self.player_pos.get("detected"):
            pmx = mx + int(self.player_pos["x_pct"] / 100.0 * mw)
            pmy = my + int(self.player_pos["y_pct"] / 100.0 * mh)
            cv2.circle(vis, (pmx, pmy), 4, (0, 255, 255), -1)

        # 3. Vẽ Nhân Vật & Vòng Cự Ly An Toàn Ném W trên Màn Hình Chính
        ps = self.player_screen
        px_s = int(round(ps["x"] * sx))
        py_s = int(round(ps["y"] * sy))
        min_dist_px = int(round(float(self.config["thresholds"].get("min_attack_dist_px", 165)) * sx))

        if ps.get("detected"):
            cv2.rectangle(
                vis,
                (px_s - int(32 * sx), py_s - int(45 * sy)),
                (px_s + int(32 * sx), py_s + int(30 * sy)),
                (52, 211, 153),
                2,
            )
            cv2.putText(
                vis,
                _ascii_label(f"PLAYER ({self.current_plat_name})"),
                (max(10, px_s - int(85 * sx)), max(20, py_s - int(52 * sy))),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (52, 211, 153),
                2,
            )
            # Vẽ 2 vạch giới hạn cự ly tối thiểu (165px) hai bên nhân vật: Quái lọt vào trong vạch này -> ALT+E lùi ngay!
            for sign in (-1, 1):
                kx = px_s + sign * min_dist_px
                if 0 <= kx < tw:
                    cv2.line(vis, (kx, py_s - int(45 * sy)), (kx, py_s + int(25 * sy)), (0, 200, 255), 2)

        if ps.get("detected") and self.last_throw_dir in ("LEFT", "RIGHT"):
            sgn = -1 if self.last_throw_dir == "LEFT" else 1
            ax0, ay0 = px_s, py_s - int(60 * sy)
            cv2.arrowedLine(vis, (ax0, ay0), (ax0 + sgn * int(70 * sx), ay0), (255, 0, 255), 3, tipLength=0.35)
            cv2.putText(vis, "NEM W " + self.last_throw_dir, (max(10, ax0 - 40), max(15, ay0 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 2)

        # 4. Vẽ Khung Khóa Mục Tiêu Quái (Coolie Zombie) & Khoảng Cách (dx)
        for m in self.screen_monsters:
            bx = int(round(m["x"] * sx))
            by = int(round(m["y"] * sy))
            bw = int(round(m["w"] * sx))
            bh = int(round(m["h"] * sy))
            mcx = int(round(m["cx"] * sx))
            mcy = int(round(m["cy"] * sy))
            col = (0, 0, 255) if m["dist_px"] < 165 else ((0, 255, 120) if m["same_floor"] else (0, 180, 255))
            cv2.rectangle(vis, (bx, by), (bx + bw, by + bh), col, 2)
            is_lock = bool(self.locked_target) and abs(m["cx"] - self.locked_target["cx"]) < 4 and abs(m["cy"] - self.locked_target["cy"]) < 4
            if is_lock:
                cv2.rectangle(vis, (bx - 4, by - 4), (bx + bw + 4, by + bh + 4), (255, 0, 255), 3)
            label = ("[KHOA] " if is_lock else "") + f"{m.get('type', 'MOB')} dx={m['dx']:+d}px" + (" [CUNG TANG]" if m["same_floor"] else " [KHAC TANG]")
            cv2.putText(vis, label, (max(10, bx - 25), max(20, by - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.50, col, 2)
            if ps.get("detected"):
                cv2.line(vis, (px_s, py_s), (mcx, mcy), col, 2)

        ok, buf = cv2.imencode(".jpg", vis, [int(cv2.IMWRITE_JPEG_QUALITY), 76])
        res_bytes = buf.tobytes() if ok else b""
        if res_bytes:
            self._cached_preview_bytes = res_bytes
            self._cached_preview_time = time.time()
        return res_bytes

    def get_status(self) -> dict:
        safe_min_x, safe_max_x, _ = self._get_current_safe_bounds()
        prof = self.get_active_profile()
        return {
            "running": self.running,
            "paused_by_radar": self.paused_by_radar,
            "captcha_detected": self.captcha_detected,
            "hw_connected": self.hw.connected,
            "hw_port": self.hw.port,
            "hw_info": self.hw.device_info,
            "last_hw_action": self.hw.last_action,
            "total_commands": self.hw.total_commands_sent,
            "playbook": self.current_playbook,
            "patrol_dir": self.patrol_dir,
            "player_pos": self.player_pos,
            "player_screen": self.player_screen,
            "last_throw_dir": self.last_throw_dir,
            "kills": self.kills,
            "retreat_extra": self.retreat_extra,
            "minimap_room": self.minimap_room,
            "frame_live": self.has_live_frame(),
            "templates": len(self.mob_templates),
            "start_in": max(0.0, round(self.start_delay_until - time.time(), 1)),
            "locked_target": self.locked_target,
            "current_plat_name": self.current_plat_name,
            "mob_count": len(self.screen_monsters),
            "minimap_dots": len(self.red_dots),
            "screen_monsters": self.screen_monsters[:5],
            "screen_ropes": self.screen_ropes,
            "stranger_count": self.stranger_count,
            "safe_bounds": {"min_x": safe_min_x, "max_x": safe_max_x},
            "active_map": self.config.get("active_map", "ham_mo_3"),
            "active_profile": prof,
            "map_list": [
                {
                    "id": k,
                    "name": v.get("name", k),
                    "platforms": len(v.get("platforms", [])),
                    "ropes": len(v.get("ropes", [])),
                }
                for k, v in self.config.get("map_profiles", {}).items()
            ],
            "stream_active": (time.time() - self.last_browser_frame_time < 3.0),
            "resolution": self.config.get("resolution", "AUTO"),
            "detected_monitor_res": getattr(self, "detected_monitor_res", ""),
            "detected_game_res": getattr(self, "detected_game_res", ""),
            "resolution_options": list(RESOLUTION_PRESETS.keys()),
            "config": self.config,
            "quick_replies": KOREAN_QUICK_REPLIES,
            "logs": self.logs[:30],
        }
