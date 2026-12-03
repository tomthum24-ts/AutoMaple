"""
Bộ Ghi Hình & Học Trực Tiếp Bằng Mắt Thần Vision (Không Phụ Thuộc Bàn Phím Máy Chính) Trong 10 Phút (600s):
- Bám sát 100% từng chuyển động của nhân vật anh Bin trên màn hình game & minimap (10 mẫu/giây):
  1) Tự phát hiện LEO DÂY qua quỹ đạo chấm vàng đi lên thẳng đứng (|dx| <= 1.2%, dy <= -4.5%) -> trích xuất chính xác:
     grab_x (tọa độ bám dây), start_y, exit_y, exit_raw_y (điểm nhảy khỏi dây), up_sec (thời gian leo), exit_side (LEFT/RIGHT) & land_x.
  2) Tự phát hiện LƯỚT ALT+E TÌM KHOẢNG TRỐNG qua vận tốc phóng ngang đột변 (|dx| >= 3.0% trong 0.25..0.45s) -> trích xuất:
     hướng lướt, cự ly quái lúc bấm ALT+E, và khoảng trống đáp xuống.
  3) Tự phát hiện ĐỨNG XẢ W & HẠ GỤC QUÁI trên từng tầng -> trích xuất cự ly xả W chuẩn và phạm vi quét sạch mỗi tầng (min_x .. max_x).
- Lưu liên tục mỗi 10s lên Cloud Vault (cloud_vault_ropes.json & OneDrive/MaplePlanet_CloudBackup).
"""
import json
import os
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

DURATION_SEC = 600.0
SAMPLE_INTERVAL = 0.10
BASE_DIR = r"C:\Users\GoKu\.gemini\antigravity\scratch\maple_planet_auto"
CLOUD_DIR = r"C:\Users\GoKu\OneDrive\MaplePlanet_CloudBackup"
os.makedirs(CLOUD_DIR, exist_ok=True)

SESSION_FILE = os.path.join(BASE_DIR, "bin_learned_10m_session.json")
CLOUD_SESSION_FILE = os.path.join(CLOUD_DIR, "bin_learned_10m_session.json")


def floor_of(y: float, x: float) -> int:
    if y >= 73.5:
        return 1
    if y >= 47.0 or (x < 12.2 and y >= 41.5) or (x > 64.8 and y >= 31.0):
        return 2
    if (x <= 32.2 and y < 22.0) or (x >= 57.0 and y < 28.5) or y < 19.5:
        return 4
    return 3


def main():
    # Xóa sạch dữ liệu 10 phút cũ bị lỗi trước khi bắt đầu ghi mới
    for p in (SESSION_FILE, CLOUD_SESSION_FILE):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass

    # Tạm dừng Auto để anh Bin điều khiển mẫu
    try:
        req = urllib.request.Request("http://127.0.0.1:8668/api/stop", method="POST")
        urllib.request.urlopen(req, timeout=2).read()
    except Exception:
        pass

    t0 = time.time()
    samples = []
    climb_events = []
    drop_events = []
    w_combat_samples = []
    dash_retreat_samples = []
    floor_sweeps = []

    cur_climb = None
    cur_floor = None
    floor_enter_t = t0
    floor_min_x = 100.0
    floor_max_x = 0.0
    floor_mobs_killed = 0
    prev_same_count = 0
    last_dash_det_t = 0.0
    last_save_t = t0
    last_log_t = t0

    print("[START] Đã xóa dữ liệu 10 phút cũ! Bắt đầu bám sát 100% thao tác của anh Bin bằng Vision trong 600s (10 phút)...", flush=True)

    while True:
        now = time.time()
        elapsed = now - t0
        if elapsed >= DURATION_SEC:
            break

        try:
            with urllib.request.urlopen("http://127.0.0.1:8668/api/status", timeout=1.5) as r:
                st = json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(SAMPLE_INTERVAL)
            continue

        pos = st.get("player_pos", {})
        if not pos.get("detected"):
            time.sleep(SAMPLE_INTERVAL)
            continue

        x = float(pos.get("x_pct", 50.0))
        y = float(pos.get("y_pct", 50.0))
        raw_y = float(pos.get("raw_y_pct", y))
        fl = floor_of(y, x)
        room = st.get("minimap_room", {})
        mobs = st.get("screen_monsters", [])
        same_mobs = [m for m in mobs if m.get("same_floor")]
        near_same = same_mobs[0] if same_mobs else None

        if len(same_mobs) < prev_same_count:
            floor_mobs_killed += (prev_same_count - len(same_mobs))
        prev_same_count = len(same_mobs)

        # 1. Theo dõi phạm vi quét sạch mỗi tầng (min_x .. max_x) và sự kiện chuyển tầng
        if cur_floor is None:
            cur_floor = fl
            floor_enter_t = now
            floor_min_x = x
            floor_max_x = x
            floor_mobs_killed = 0
        elif fl != cur_floor:
            dwell = round(now - floor_enter_t, 2)
            if dwell >= 1.5:
                floor_sweeps.append({
                    "t": round(elapsed, 1),
                    "from_floor": cur_floor,
                    "to_floor": fl,
                    "dwell_sec": dwell,
                    "min_x": round(floor_min_x, 1),
                    "max_x": round(floor_max_x, 1),
                    "mobs_cleared": floor_mobs_killed,
                    "exit_x": round(x, 1),
                    "exit_y": round(y, 1),
                    "exit_raw_y": round(raw_y, 1),
                })
                if fl < cur_floor:
                    drop_events.append({
                        "t": round(elapsed, 1),
                        "from_floor": cur_floor,
                        "to_floor": fl,
                        "drop_x": round(x, 1),
                        "drop_y": round(y, 1),
                    })
                print(
                    f"[{elapsed:5.1f}s] ĐỔI TẦNG T{cur_floor}->T{fl} | Quét X={floor_min_x:.1f}%..{floor_max_x:.1f}% ({dwell:.1f}s, hạ ~{floor_mobs_killed} quái) | tại x={x:.1f}%, y={y:.1f}% (raw={raw_y:.1f}%)",
                    flush=True,
                )
            cur_floor = fl
            floor_enter_t = now
            floor_min_x = x
            floor_max_x = x
            floor_mobs_killed = 0
        else:
            floor_min_x = min(floor_min_x, x)
            floor_max_x = max(floor_max_x, x)

        # 2. Phát hiện LEO DÂY bằng Vision (x giữ nguyên trong khoảng +-1.1% và y giảm đi lên)
        if len(samples) >= 3:
            p3 = samples[-3]
            dx3 = x - p3["x"]
            dy3 = y - p3["y"]
            draw3 = raw_y - p3["raw_y"]
            dt3 = max(0.05, round(elapsed - p3["t"], 2))

            # Bắt đầu leo dây: x gần như cố định (|dx3| <= 1.0%) và y giảm >= 2.2%
            if cur_climb is None and abs(dx3) <= 1.0 and (dy3 <= -2.2 or draw3 <= -2.2):
                cur_climb = {
                    "t_start": p3["t"],
                    "from_floor": p3["fl"],
                    "grab_x": p3["x"],
                    "start_y": p3["y"],
                    "start_raw_y": p3["raw_y"],
                    "min_y": min(y, p3["y"]),
                    "min_raw_y": min(raw_y, p3["raw_y"]),
                    "last_climb_t": elapsed,
                }
            elif cur_climb is not None:
                if abs(x - cur_climb["grab_x"]) <= 1.4:
                    if y < cur_climb["min_y"]:
                        cur_climb["min_y"] = y
                        cur_climb["last_climb_t"] = elapsed
                    if raw_y < cur_climb["min_raw_y"]:
                        cur_climb["min_raw_y"] = raw_y
                        cur_climb["last_climb_t"] = elapsed
                # Đã nhảy tách khỏi dây (|x - grab_x| >= 2.0%) hoặc ngừng leo > 0.9s
                if abs(x - cur_climb["grab_x"]) >= 2.0 or (elapsed - cur_climb["last_climb_t"]) >= 0.9:
                    dy_climbed = max(
                        cur_climb["start_y"] - cur_climb["min_y"],
                        cur_climb["start_raw_y"] - cur_climb["min_raw_y"],
                    )
                    if dy_climbed >= 4.5:
                        side = "RIGHT" if x > cur_climb["grab_x"] else "LEFT"
                        up_dur = round(max(0.4, cur_climb["last_climb_t"] - cur_climb["t_start"]), 2)
                        ev = {
                            "t": round(cur_climb["t_start"], 1),
                            "from_floor": cur_climb["from_floor"],
                            "to_floor": fl,
                            "grab_x": round(cur_climb["grab_x"], 1),
                            "start_y": round(cur_climb["start_y"], 1),
                            "exit_y": round(cur_climb["min_y"], 1),
                            "exit_raw_y": round(cur_climb["min_raw_y"], 1),
                            "up_sec": up_dur,
                            "exit_side": side,
                            "land_x": round(x, 1),
                        }
                        climb_events.append(ev)
                        print(
                            f"[{elapsed:5.1f}s] 🧗 LEO DÂY T{ev['from_floor']}->T{ev['to_floor']} | grab_x={ev['grab_x']}% | exit_y={ev['exit_y']}% (raw={ev['exit_raw_y']}%) | up_sec={ev['up_sec']}s | bay={side} -> x={ev['land_x']}%",
                            flush=True,
                        )
                    cur_climb = None

            # 3. Phát hiện LƯỚT ALT+E TÌM KHOẢNG TRỐNG bằng Vision (tốc độ ngang >= 3.0% trong ~0.3s khi không leo dây)
            if cur_climb is None and abs(dx3) >= 3.0 and abs(dy3) <= 6.5 and (elapsed - last_dash_det_t) >= 0.45:
                last_dash_det_t = elapsed
                dash_dir = "RIGHT" if dx3 > 0 else "LEFT"
                prev_near = p3.get("near_dx")
                dash_retreat_samples.append({
                    "t": round(elapsed, 1),
                    "floor": fl,
                    "from_x": p3["x"],
                    "to_x": x,
                    "dash_dir": dash_dir,
                    "room_left": room.get("LEFT"),
                    "room_right": room.get("RIGHT"),
                    "mob_dx_before": prev_near,
                    "mob_dist_before": abs(prev_near) if prev_near is not None else None,
                    "mob_dx_after": near_same["dx"] if near_same else None,
                    "mob_dist_after": near_same["dist_px"] if near_same else None,
                })
                if prev_near is not None:
                    print(
                        f"[{elapsed:5.1f}s] ⚡ ALT+E {dash_dir} ({p3['x']:.1f}%->{x:.1f}%) khi quái ở dx={prev_near:+d}px -> sau lướt cách {near_same['dist_px'] if near_same else 'xa'}px",
                        flush=True,
                    )

            # 4. Phát hiện ĐỨNG XẢ W (nhân vật đứng yên |dx3| <= 0.5% khi có quái cùng tầng trong tầm <= 500px)
            if cur_climb is None and abs(dx3) <= 0.5 and near_same is not None and near_same["dist_px"] <= 500:
                w_combat_samples.append({
                    "t": round(elapsed, 1),
                    "floor": fl,
                    "x": x,
                    "mob_dx": near_same["dx"],
                    "mob_dy": near_same["dy"],
                    "mob_dist": near_same["dist_px"],
                    "mob_type": near_same["type"],
                    "same_count": len(same_mobs),
                })

        samples.append({
            "t": round(elapsed, 2),
            "x": x,
            "y": y,
            "raw_y": raw_y,
            "fl": fl,
            "same": len(same_mobs),
            "near_dx": near_same["dx"] if near_same else None,
            "near_dy": near_same["dy"] if near_same else None,
        })

        if now - last_log_t >= 20.0:
            last_log_t = now
            print(
                f"[{elapsed:5.1f}s / 600s] Bám sát anh Bin: Tầng {fl} ({x:.1f}%, {y:.1f}% raw={raw_y:.1f}%) | "
                f"Leo dây: {len(climb_events)} | Đổi tầng: {len(floor_sweeps)} | ALT+E: {len(dash_retreat_samples)} | Xả W: {len(w_combat_samples)}",
                flush=True,
            )

        if now - last_save_t >= 10.0:
            last_save_t = now
            payload = {
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "elapsed_sec": round(elapsed, 1),
                "climb_events": climb_events,
                "floor_sweeps": floor_sweeps,
                "drop_events": drop_events,
                "dash_retreat_count": len(dash_retreat_samples),
                "w_combat_count": len(w_combat_samples),
                "dash_retreat_samples": dash_retreat_samples[-300:],
                "w_combat_samples": w_combat_samples[-400:],
            }
            for p in (SESSION_FILE, CLOUD_SESSION_FILE):
                try:
                    with open(p, "w", encoding="utf-8") as f:
                        json.dump(payload, f, indent=2, ensure_ascii=False)
                except Exception:
                    pass

        time.sleep(SAMPLE_INTERVAL)

    summary = {
        "completed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_sec": DURATION_SEC,
        "total_frames": len(samples),
        "climb_events": climb_events,
        "floor_sweeps": floor_sweeps,
        "drop_events": drop_events,
        "dash_retreat_samples": dash_retreat_samples,
        "w_combat_samples": w_combat_samples,
    }
    for p in (SESSION_FILE, CLOUD_SESSION_FILE):
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    print(
        f"[DONE 600s] Hoàn tất 10 phút bám sát Vision! Tổng mẫu: {len(samples)} | Leo dây: {len(climb_events)} | "
        f"Đổi tầng: {len(floor_sweeps)} | ALT+E: {len(dash_retreat_samples)} | Xả W: {len(w_combat_samples)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
