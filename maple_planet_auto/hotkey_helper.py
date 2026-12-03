"""
Phím tắt toàn cục cho Maple Planet Auto (chạy trong phiên đăng nhập của anh Bin để đọc được bàn phím).
  F1 = CHẠY auto      F2 = DỪNG auto      (đổi được trong cấu hình trên web)
Bấm ở bất cứ đâu, kể cả đang đứng trong game. Có tiếng bíp: cao = chạy, trầm = dừng.
"""
import ctypes
import time
import winsound

import requests

SERVER = "http://127.0.0.1:8668"
user32 = ctypes.windll.user32

VK = {
    "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF, "\\": 0xDC,
    "-": 0xBD, "=": 0xBB, "`": 0xC0, "PAUSE": 0x13, "SCROLLLOCK": 0x91, "INSERT": 0x2D, "DELETE": 0x2E,
    "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "NUM+": 0x6B, "NUM-": 0x6D,
}
for i in range(1, 13):
    VK[f"F{i}"] = 0x6F + i
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    VK[c] = ord(c)


def vk_of(name: str):
    return VK.get(str(name).strip().upper()) or VK.get(str(name).strip())


def post(path: str):
    try:
        requests.post(SERVER + path, json={"source": "hotkey"}, timeout=3)
        return True
    except Exception:
        return False


def main():
    keys = {"start": "F1", "stop": "F2"}
    last_cfg = 0.0
    down = {"start": False, "stop": False}
    print("Hotkey helper dang chay. Phim CHAY = F1 , DUNG = F2  (Ctrl+C de thoat)")
    while True:
        now = time.time()
        if now - last_cfg > 3.0:
            last_cfg = now
            try:
                keys = requests.get(SERVER + "/api/hotkeys", timeout=2).json().get("hotkeys", keys)
            except Exception:
                pass
        for action in ("start", "stop"):
            vk = vk_of(keys.get(action, ""))
            if not vk:
                continue
            pressed = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if pressed and not down[action]:
                ok = post("/api/" + action)
                try:
                    if action == "start":
                        winsound.Beep(1500 if ok else 300, 140)
                    else:
                        winsound.Beep(500, 260)
                except Exception:
                    pass
            down[action] = pressed
        time.sleep(0.02)


if __name__ == "__main__":
    main()
