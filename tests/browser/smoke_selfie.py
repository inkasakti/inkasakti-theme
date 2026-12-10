"""Browser smoke test of the selfie camera (fake camera, mocked Frappe API).

Not part of the unit suite: needs Playwright + Chromium.
  python3 tests/browser/smoke_selfie.py             # face guidance loads, waits for a face
  python3 tests/browser/smoke_selfie.py --block-mp  # guidance blocked: manual shutter, full check-in
  python3 tests/browser/smoke_selfie.py --block-mp --far  # ~3.5 km from the office: reason + note required
"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = Path(tempfile.mkdtemp())
(SITE / "assets").mkdir()
os.symlink(ROOT / "inkasakti_theme" / "public", SITE / "assets" / "inkasakti_theme")
shutil.copy(Path(__file__).with_name("selfie_page.html"), SITE / "index.html")
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "-d", str(SITE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, permissions=["camera", "geolocation"], geolocation={"latitude": -2.531, "longitude": 140.70} if "--far" in sys.argv else {"latitude": -2.55992, "longitude": 140.71406})
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        if "--block-mp" in sys.argv: pg.route("**/vendor/mediapipe/**", lambda r: r.abort())
        pg.goto("http://localhost:8765/index.html")
        pg.wait_for_timeout(800)
        pg.click("#open-checkin-modal span")
        pg.wait_for_selector(".ik-cam", timeout=5000)
        pg.wait_for_timeout(3000)
        print("status@3s:", pg.text_content(".ik-cam-status"), "| title:", pg.text_content(".ik-cam-title"), "| gps:", pg.text_content(".ik-cam-gps"))
        pg.screenshot(path="/tmp/smoke-camera.png")
        # fake camera shows no face: wait for the manual shutter (10 s) if guidance did not take a photo
        try:
            pg.wait_for_selector(".ik-cam-shutter:not([hidden])", timeout=12000)
            print("manual shutter shown:", pg.text_content(".ik-cam-status"))
            pg.click(".ik-cam-shutter")
        except Exception:
            print("no manual shutter; detector loaded:", pg.text_content(".ik-cam-status"))
            print("errors:", errors)
            sys.exit(0)  # the fake camera shows no face, so nothing more happens without --block-mp
        pg.wait_for_selector(".ik-cam-send:not([hidden])", timeout=8000)
        pg.wait_for_timeout(500)
        print("gps line:", pg.text_content(".ik-cam-gps"), "| reason shown:", pg.is_visible(".ik-cam-reason"), "| send enabled:", pg.is_enabled(".ik-cam-send"))
        if "--far" in sys.argv:
            pg.click("[data-reason='Kerja lapangan']")
            print("after reason, send enabled:", pg.is_enabled(".ik-cam-send"))
            pg.fill(".ik-cam-reason textarea", "Pasang kasur di rumah pelanggan")
            print("after note, send enabled:", pg.is_enabled(".ik-cam-send"))
        pg.screenshot(path="/tmp/smoke-review.png")
        pg.click(".ik-cam-send")
        pg.wait_for_selector(".ik-toast", timeout=5000)
        print("toast:", pg.text_content(".ik-toast"))
        print("hrms modal opened:", pg.evaluate("window.hrmsModalOpened"))
        print("calls:", json.dumps(pg.evaluate("window.calls")))
        print("overlay closed:", pg.query_selector(".ik-cam") is None)
        print("errors:", errors)
        b.close()
finally:
    srv.terminate()
