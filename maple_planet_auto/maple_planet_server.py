import os
import asyncio
import uvicorn
from fastapi import FastAPI, Body, Request
from fastapi.responses import HTMLResponse, Response, JSONResponse, StreamingResponse

from vision_radar_engine import MaplePlanetEngine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config_maple_planet.json")
UI_HTML_PATH = os.path.join(BASE_DIR, "maple_planet_ui.html")

app = FastAPI(title="Maple Planet Nexon KR - AI Auto & Radar Suite")
engine = MaplePlanetEngine(config_path=CONFIG_PATH)


@app.get("/", response_class=HTMLResponse)
def index():
    with open(UI_HTML_PATH, "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/status")
def get_status():
    return JSONResponse(engine.get_status())


@app.get("/api/preview.jpg")
def get_preview():
    jpg_bytes = engine.get_annotated_preview_jpeg()
    return Response(
        content=jpg_bytes,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/api/stream.mjpg")
async def stream_mjpg():
    async def _gen():
        while True:
            jpg = engine.get_annotated_preview_jpeg()
            if jpg:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n"
                )
            await asyncio.sleep(0.032)

    return StreamingResponse(
        _gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


def _build_vision_hud() -> dict:
    return {
        "player_pos": engine.player_pos,
        "player_screen": engine.player_screen,
        "screen_monsters": engine.screen_monsters[:6],
        "locked_target": engine.locked_target,
        "current_plat_name": engine.current_plat_name,
        "last_throw_dir": engine.last_throw_dir,
        "mob_count": len(engine.screen_monsters),
        "playbook": engine.current_playbook,
    }


@app.post("/api/upload_frame_bin")
async def upload_frame_bin(request: Request):
    raw_bytes = await request.body()
    ok = engine.ingest_browser_frame_bytes(raw_bytes)
    res = _build_vision_hud()
    res["ok"] = ok
    return res


@app.get("/api/raw.jpg")
def get_raw():
    """Khung hình game gốc (chưa vẽ chú thích) - dùng để hiệu chỉnh luật nhận diện ngoại tuyến."""
    import cv2
    with engine.frame_lock:
        fr = None if engine.latest_frame_bgr is None else engine.latest_frame_bgr.copy()
    if fr is None:
        return Response(content=b"", media_type="image/jpeg")
    ok, buf = cv2.imencode(".jpg", fr, [int(cv2.IMWRITE_JPEG_QUALITY), 93])
    return Response(content=buf.tobytes() if ok else b"", media_type="image/jpeg")


@app.post("/api/upload_frame")
def upload_frame(payload: dict = Body(default={})):
    img_b64 = payload.get("image", "")
    ok = engine.ingest_browser_frame(img_b64)
    return {"ok": ok}


@app.post("/api/set_resolution")
def set_resolution(payload: dict = Body(default={})):
    res = payload.get("resolution", "1280x720")
    ok = engine.set_resolution(res)
    return {"ok": ok, "resolution": engine.config.get("resolution")}


@app.post("/api/scan_map")
def scan_map():
    prof = engine.scan_current_map()
    return {"ok": True, "profile": prof, "status": engine.get_status()}


@app.post("/api/reset_map_preset")
def reset_map_preset(payload: dict = Body(default={})):
    prof = engine.reset_map_to_preset(payload.get("map_id"))
    return {"ok": True, "profile": prof, "status": engine.get_status()}


@app.post("/api/set_farm_mode")
def set_farm_mode(payload: dict = Body(default={})):
    mode = payload.get("farm_mode", "VERTICAL_CYCLE")
    prof = engine.set_farm_mode(mode)
    return {"ok": True, "profile": prof, "status": engine.get_status()}


@app.post("/api/select_map")
def select_map(payload: dict = Body(default={})):
    map_id = payload.get("map_id", "ham_mo_3")
    map_name = payload.get("map_name")
    prof = engine.select_or_create_map(map_id, map_name)
    return {"ok": True, "profile": prof, "status": engine.get_status()}


@app.post("/api/update_zones")
def update_zones(payload: dict = Body(default={})):
    prof = engine.update_map_zones(
        farm_zone=payload.get("farm_zone"),
        add_obstacle=payload.get("add_obstacle"),
        clear_zones=bool(payload.get("clear_zones", False)),
    )
    return {"ok": True, "profile": prof, "status": engine.get_status()}


@app.post("/api/learn_mob")
def learn_mob(payload: dict = Body(default={})):
    res = engine.learn_mob(
        float(payload.get("fx0", 0)), float(payload.get("fy0", 0)),
        float(payload.get("fx1", 0)), float(payload.get("fy1", 0)),
        str(payload.get("name", "mob")),
    )
    return {**res, "status": engine.get_status()}


@app.post("/api/clear_mobs")
def clear_mobs():
    n = engine.clear_templates()
    return {"ok": True, "removed": n}


@app.post("/api/start")
def start_auto(payload: dict = Body(default={})):
    engine.start_auto(str(payload.get("source", "web")))
    return {"ok": True, "running": engine.running}


@app.post("/api/stop")
def stop_auto(payload: dict = Body(default={})):
    engine.stop_auto(str(payload.get("source", "web")))
    return {"ok": True, "running": engine.running}


@app.get("/api/hotkeys")
def get_hotkeys():
    return {"hotkeys": engine.config.get("hotkeys", {"start": "F1", "stop": "F2"}), "running": engine.running}


@app.post("/api/reconnect_hw")
def reconnect_hw(payload: dict = Body(default={})):
    port = payload.get("port")
    ok = engine.hw.connect(target_port=port)
    engine.add_log("INFO" if ok else "WARN", f"Kết nối lại mạch Leonardo: {engine.hw.device_info}")
    return {"ok": ok, "hw_info": engine.hw.device_info, "hw_port": engine.hw.port}


@app.post("/api/test_hw")
def test_hw(payload: dict = Body(default={})):
    action = payload.get("action", "PING")
    if action == "PING":
        resp = engine.hw.send_raw("PING")
        engine.add_log("INFO", f"🔌 Test PING Mạch Leonardo -> {resp}")
        return {"ok": "PONG" in resp, "resp": resp}
    elif action == "MOUSE_WIGGLE":
        engine.hw.move_mouse_relative_bezier(180, -90, duration_sec=0.35)
        engine.hw.move_mouse_relative_bezier(-180, 90, duration_sec=0.35)
        engine.add_log("INFO", "🖱️ Đã test lướt chuột đường cong Bezier phần cứng thành công!")
        return {"ok": True, "resp": "BEZIER_OK"}
    elif action == "TEST_KEY":
        key = payload.get("key", "Z")
        resp = engine.hw.key_tap(key, 65)
        engine.add_log("INFO", f"⌨️ Đã test gõ phím phần cứng [{key}] -> {resp}")
        return {"ok": True, "resp": resp}
    elif action == "TEST_DASH":
        engine.test_dash(str(payload.get("dir", "RIGHT")), float(payload.get("delay", 3)))
        return {"ok": True, "resp": "DASH_SCHEDULED"}
    elif action == "ALARM":
        engine.trigger_alarm("Test Còi Báo Động & Gửi Ảnh Telegram!", engine.latest_frame_bgr)
        return {"ok": True, "resp": "ALARM_TRIGGERED"}
    return {"ok": False}


@app.post("/api/quick_reply")
def quick_reply(payload: dict = Body(default={})):
    reply_id = payload.get("id", "spot_taken")
    ok = engine.send_korean_quick_reply(reply_id)
    return {"ok": ok}


@app.post("/api/click_grid")
def click_grid(payload: dict = Body(default={})):
    cell = payload.get("cell", "A1")
    resp = engine.click_captcha_grid_cell(cell)
    return {"ok": True, "resp": resp}


@app.post("/api/save_config")
def save_config(payload: dict = Body(default={})):
    cfg = engine.save_config(payload)
    engine.add_log("INFO", "💾 Đã lưu cấu hình phím, tọa độ ROI & ngưỡng Auto!")
    return {"ok": True, "config": cfg}


@app.post("/api/cloud/save")
def cloud_save(payload: dict = Body(default={})):
    res = engine.save_cloud_backup(
        str(payload.get("email", "")),
        str(payload.get("webhook_url", "")),
    )
    return {**res, "status": engine.get_status()}


@app.post("/api/cloud/restore")
def cloud_restore():
    res = engine.restore_cloud_backup()
    return {**res, "status": engine.get_status()}


if __name__ == "__main__":
    print("=========================================================")
    print("  MAPLE PLANET AI SERVER DANG CHAY TAI: http://127.0.0.1:8668")
    print(f"  Arduino Leonardo: {engine.hw.device_info}")
    print("  Phim CHAY = F1 | DUNG = F2")
    print("=========================================================")
    uvicorn.run(app, host="127.0.0.1", port=8668, log_level="warning")

