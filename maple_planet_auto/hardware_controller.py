import time
import math
import random
import ctypes
import threading
import serial
import serial.tools.list_ports


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def get_cursor_pos() -> tuple[int, int] | None:
    pt = POINT()
    ok = ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    if not ok:
        return None
    return int(pt.x), int(pt.y)


class LeonardoHardwareController:
    """
    Controls the Arduino Leonardo R3 (ATmega32u4) Hardware USB HID Keyboard & Mouse.
    Includes Gaussian timing humanizer and Bezier curve wrist mouse movement.
    """

    def __init__(self, port: str = "AUTO", baudrate: int = 9600):
        self.port = port
        self.baudrate = baudrate
        self.ser: serial.Serial | None = None
        self.lock = threading.Lock()
        self.connected = False
        self.device_info = "Chưa kết nối"
        self.last_action = "IDLE"
        self.total_commands_sent = 0

    def find_leonardo_port(self) -> str | None:
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            desc = f"{p.description} {p.hwid}".upper()
            if "2341" in desc or "LEONARDO" in desc or "ATMEGA" in desc or "USB SERIAL" in desc:
                return p.device
        for p in ports:
            if p.device.upper() != "COM1":
                return p.device
        return None

    def connect(self, target_port: str | None = None) -> bool:
        with self.lock:
            if self.ser and self.ser.is_open:
                try:
                    self.ser.close()
                except Exception:
                    pass
            port_to_use = (
                target_port
                or (None if self.port in ("AUTO", "", None) else self.port)
                or self.find_leonardo_port()
            )
            if not port_to_use:
                self.connected = False
                self.device_info = "Không tìm thấy cổng COM Arduino"
                return False
            try:
                self.ser = serial.Serial(port_to_use, self.baudrate, timeout=0.4, write_timeout=0.5)
                self.ser.dtr = True
                self.ser.rts = True
                time.sleep(0.35)
                self.ser.reset_input_buffer()
                self.ser.write(b"PING\n")
                self.ser.flush()
                resp = self.ser.readline().decode("utf-8", errors="ignore").strip().upper()
                self.port = port_to_use
                self.connected = True
                if "OK" in resp or "READY" in resp or "PONG" in resp:
                    self.device_info = f"Arduino Leonardo R3 HID ({port_to_use}) - READY"
                else:
                    self.device_info = f"Arduino Leonardo R3 ({port_to_use}) - Connected"
                return True
            except Exception as e:
                # Fallback if config had old port like COM3 when Leonardo is on COM5
                auto_port = self.find_leonardo_port()
                if auto_port and auto_port != port_to_use:
                    try:
                        self.ser = serial.Serial(auto_port, self.baudrate, timeout=0.4, write_timeout=0.5)
                        self.ser.dtr = True
                        self.ser.rts = True
                        time.sleep(0.35)
                        self.ser.reset_input_buffer()
                        self.ser.write(b"PING\n")
                        self.ser.flush()
                        resp = self.ser.readline().decode("utf-8", errors="ignore").strip().upper()
                        self.port = auto_port
                        self.connected = True
                        self.device_info = f"Arduino Leonardo R3 HID ({auto_port}) - READY"
                        return True
                    except Exception:
                        pass
                self.connected = False
                self.device_info = f"Lỗi kết nối {port_to_use}: {e}"
                return False

    @staticmethod
    def _translate_cmd(cmd: str) -> str:
        s = cmd.strip()
        u = s.upper()
        if u in ("RELALL", "STOP", "RELEASE_ALL"):
            return "RELEASE_ALL"
        if u.startswith("KD:"):
            return f"{u[3:]}_DOWN"
        if u.startswith("KU:"):
            return f"{u[3:]}_UP"
        if u.startswith("KP:"):
            parts = u.split(":")
            return parts[1]
        return s

    def send_raw(self, cmd: str) -> str:
        with self.lock:
            if not self.ser or not self.ser.is_open:
                self.connected = False
                return "ERR:NOT_CONNECTED"
            try:
                wire_cmd = self._translate_cmd(cmd)
                line = f"{wire_cmd}\n".encode("utf-8")
                self.ser.write(line)
                self.ser.flush()
                self.total_commands_sent += 1
                self.last_action = wire_cmd
                resp = self.ser.readline().decode("utf-8", errors="ignore").strip()
                return resp
            except Exception as e:
                self.connected = False
                self.device_info = f"Mất kết nối Serial: {e}"
                return f"ERR:{e}"

    @staticmethod
    def human_hold_ms(base_ms: int = 68, std_ms: int = 16) -> int:
        val = int(random.gauss(base_ms, std_ms))
        return max(28, min(220, val))

    def key_tap(self, key: str, base_hold_ms: int = 68) -> str:
        return self.send_raw(f"{key.upper()}")

    def key_down(self, key: str) -> str:
        return self.send_raw(f"{key.upper()}_DOWN")

    def key_up(self, key: str) -> str:
        return self.send_raw(f"{key.upper()}_UP")

    def combo_jump_attack(self, jump_key: str = "ALT", attack_key: str = "CTRL") -> str:
        return self.send_raw(f"JUMP_RIGHT")

    def release_all(self) -> str:
        return self.send_raw("RELEASE_ALL")

    def move_mouse_relative_bezier(self, delta_x: int, delta_y: int, duration_sec: float = 0.35) -> bool:
        """
        Pure hardware relative Bezier mouse movement: glides cursor by (delta_x, delta_y)
        along a natural curved wrist path without needing desktop GetCursorPos privileges.
        """
        dist = math.hypot(delta_x, delta_y)
        if dist < 2:
            return True

        steps = max(14, min(55, int(dist / 10)))
        ctrl1_x = delta_x * 0.28 + random.randint(-35, 35)
        ctrl1_y = delta_y * 0.15 + random.randint(-35, 35)
        ctrl2_x = delta_x * 0.72 + random.randint(-20, 20)
        ctrl2_y = delta_y * 0.85 + random.randint(-20, 20)

        prev_x, prev_y = 0.0, 0.0
        step_sleep = max(0.004, duration_sec / steps)

        for i in range(1, steps + 1):
            t = i / steps
            u = 1.0 - t
            bx = 3 * (u ** 2) * t * ctrl1_x + 3 * u * (t ** 2) * ctrl2_x + (t ** 3) * delta_x
            by = 3 * (u ** 2) * t * ctrl1_y + 3 * u * (t ** 2) * ctrl2_y + (t ** 3) * delta_y
            dx = int(round(bx - prev_x))
            dy = int(round(by - prev_y))
            if dx != 0 or dy != 0:
                dx = max(-120, min(120, dx))
                dy = max(-120, min(120, dy))
                self.send_raw(f"MM:{dx}:{dy}")
                prev_x += dx
                prev_y += dy
            time.sleep(step_sleep * random.uniform(0.85, 1.15))

        return True

    def move_mouse_bezier(self, target_x: int, target_y: int, duration_sec: float = 0.35) -> bool:
        pos = get_cursor_pos()
        if pos is None:
            # Fallback if running in non-interactive session: home to top-left then glide to target
            for _ in range(16):
                self.send_raw("MM:-120:-120")
                time.sleep(0.005)
            return self.move_mouse_relative_bezier(target_x, target_y, duration_sec)
        start_x, start_y = pos
        return self.move_mouse_relative_bezier(target_x - start_x, target_y - start_y, duration_sec)

    def click_at(self, target_x: int, target_y: int, button: str = "L", jitter_px: int = 3) -> str:
        jx = target_x + random.randint(-jitter_px, jitter_px)
        jy = target_y + random.randint(-jitter_px, jitter_px)
        self.move_mouse_bezier(jx, jy, duration_sec=random.uniform(0.25, 0.45))
        time.sleep(random.uniform(0.03, 0.08))
        hold = self.human_hold_ms(58, 12)
        return self.send_raw(f"MC:{button.upper()}:{hold}")
