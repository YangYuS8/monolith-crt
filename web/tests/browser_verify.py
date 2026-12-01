"""Run after npm run build with Python Playwright, Pillow and Chromium installed.

Set CHROMIUM_PATH to use a system browser. The HTTP server is loopback-only
and exits with the test. Only the five evidence PNGs are written to the repo.
"""

import io
import json
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / ".verify-screenshots"


class QuietHTTP(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


INSTRUMENT = """
window.metrics = {buffers:0, calls:0, tracks:[], signal:false}
const readSamples = AnalyserNode.prototype.getFloatTimeDomainData
AnalyserNode.prototype.getFloatTimeDomainData = function(samples) {
  readSamples.call(this, samples)
  if (samples.some(n => n !== 0)) metrics.signal = true
}
const create = WebGL2RenderingContext.prototype.createBuffer
WebGL2RenderingContext.prototype.createBuffer = function() {
  metrics.buffers++
  return create.call(this)
}
const ctx = AudioContext
window.AudioContext = class extends ctx {
  constructor(...args) { super(...args); metrics.calls++ }
}
const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
navigator.mediaDevices.getUserMedia = async function(...args) {
  const stream = await capture(...args)
  metrics.tracks.push(...stream.getTracks())
  return stream
}
"""
MOCK_PORT = """
let input
window.tx = []
const port = {
  open: async () => {
    port.readable = new ReadableStream({start(c) {input = c}})
    port.writable = new WritableStream({write(b) {tx.push(new TextDecoder().decode(b))}})
  },
  close: async () => { window.closedPort = true }
}
window.rx = text => input.enqueue(new TextEncoder().encode(text))
Object.defineProperty(navigator, 'serial', {value:{requestPort: async () => port}})
"""


def verify(browser, origin):
    errors, external = [], []
    context = browser.new_context(
        viewport={"width": 1520, "height": 1160},
        device_scale_factor=1.5,
        permissions=["microphone"],
    )
    context.add_init_script(INSTRUMENT)
    context.add_init_script("delete Navigator.prototype.serial")
    context.on(
        "request",
        lambda req: (
            external.append(req.url)
            if req.url.startswith("http") and not req.url.startswith(origin + "/")
            else None
        ),
    )

    def open_page():
        page = context.new_page()
        page.on(
            "console",
            lambda msg: (
                errors.append(("console.error", msg.text))
                if msg.type == "error"
                else None
            ),
        )
        page.on("pageerror", lambda exc: errors.append(("pageerror", str(exc))))
        page.goto(origin, wait_until="networkidle")
        expect(page.locator("#loading")).to_be_hidden(timeout=30000)
        return page

    p = open_page()
    click = lambda id: p.locator("#" + id).click()

    def status(text):
        expect(p.locator("#live-view")).to_contain_text(text)

    def shot(name):
        p.evaluate("window.scrollTo(0,0)")
        p.wait_for_timeout(280)
        p.screenshot(path=SHOTS / name, full_page=True)

    assert p.evaluate("metrics.calls === 0 && metrics.tracks.length === 0")
    image = (
        Image.open(io.BytesIO(p.locator("#viewport").screenshot()))
        .convert("RGB")
        .resize((160, 100))
    )
    assert len(image.getcolors(16000)) > 200
    click("dark")
    shot("01-crt-scope.png")
    click("advance")
    status("SYSTEM")
    shot("02-crt-system.png")
    click("advance")
    status("AI")
    shot("03-crt-ai.png")
    click("guard")
    status("SAFE LOCK")
    shot("04-crt-safe-lock.png")
    click("guard")
    status("AI")
    p.locator("#mode").select_option("scope")
    p.locator("#pattern").select_option("xy")
    click("microphone")
    expect(p.locator("#mic-status")).to_have_text("麦克风实时输入")
    p.wait_for_function("metrics.signal")
    click("guard")
    status("SAFE LOCK")
    assert p.evaluate(
        "metrics.tracks.length > 0 && metrics.tracks.every(t => t.readyState === 'ended')"
    )
    click("guard")
    click("microphone")
    expect(p.locator("#mic-status")).to_have_text("麦克风实时输入")
    click("advance")
    status("SYSTEM")
    assert p.evaluate("metrics.tracks.every(t => t.readyState === 'ended')")
    p.locator("#mode").select_option("scope")
    # A permission request can finish after the physical lock has engaged.
    p.evaluate("""() => {
        const capture = navigator.mediaDevices.getUserMedia
        navigator.mediaDevices.getUserMedia = async (...args) => {
            await new Promise(resolve => window.grant = resolve)
            return capture(...args)
        }
    }""")
    click("microphone")
    p.wait_for_function("typeof grant === 'function'")
    click("guard")
    p.evaluate("grant()")
    p.wait_for_function(
        "metrics.tracks.length === 3 && metrics.tracks.every(t => t.readyState === 'ended')"
    )
    click("guard")
    p.evaluate(
        "() => { navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('Denied', 'NotAllowedError') } }"
    )
    click("microphone")
    expect(p.locator("#mic-status")).to_contain_text("内置信号源")
    click("sound")
    expect(p.locator("#sound")).to_have_attribute("aria-pressed", "true")
    p.evaluate("document.activeElement.blur()")
    p.keyboard.press("1")
    expect(p.locator("#key1")).to_have_attribute("aria-pressed", "true")
    p.keyboard.press("2")
    expect(p.locator("#timebase")).to_have_text("2×")
    p.keyboard.press("ArrowUp")
    expect(p.locator("#gain")).to_have_text("52")
    p.keyboard.press("Shift+1")
    expect(p.locator("#gain")).to_have_text("50")
    p.keyboard.press("Enter")
    status("SYSTEM")
    p.keyboard.press("Space")
    status("SAFE LOCK")
    p.keyboard.press("Space")
    status("SYSTEM")
    p.locator('[data-view="exploded"]').click()
    p.keyboard.press("w")
    p.locator('[data-filter="spi"]').click()
    expect(p.locator(".pinout")).to_contain_text("GPIO12")
    p.locator("#bench > summary").click()
    expect(p.locator("#connect")).to_be_disabled()
    expect(p.locator("#serial-status")).to_contain_text("Chrome / Edge")
    click("ping")
    expect(p.locator("#serial-log")).to_contain_text('"pins_ok":true')
    click("diag")
    status("SAFE LOCK")
    click("diag")
    status("SYSTEM")
    click("telemetry")
    p.wait_for_timeout(1100)
    shot("05-exploded-wiring-webserial.png")
    buffers = p.evaluate("metrics.buffers")
    for amount in [0, 100]:
        p.locator("#explode").evaluate(
            "(el, n) => {el.value=n; el.dispatchEvent(new Event('input'))}", amount
        )
        p.wait_for_timeout(1200)
    assert p.evaluate("metrics.buffers") == buffers

    # Exercise real raycasts at the assembled CAD key and EC11 centers. The
    # deck projection is the production orthographic preset, in glTF metres.
    p.locator('[data-view="deck"]').click()
    p.keyboard.press("w")
    p.locator("#mode").select_option("scope")
    p.evaluate("document.activeElement.blur();window.scrollTo(0,0)")
    p.wait_for_timeout(1800)

    def project(point, view="deck"):
        import math

        normal = lambda v: [x / math.sqrt(sum(y * y for y in v)) for x in v]
        dot = lambda a, b: sum(x * y for x, y in zip(a, b))
        forward = normal(
            {
                "deck": [-0.15, 1.4, 0.45],
                "hero": [-0.43, 0.44, 1],
                "exploded": [-0.4, 0.5, 1],
            }[view]
        )
        right = normal([forward[2], 0, -forward[0]])
        up = [
            forward[1] * right[2],
            forward[2] * right[0] - forward[0] * right[2],
            -forward[1] * right[0],
        ]
        expanded = view == "exploded"
        center = [0.052, 0.048, -0.026] if expanded else [0.046, 0.03, -0.012]
        offset = [a - b for a, b in zip(point, center)]
        box = p.locator("#viewport").bounding_box()
        scale = min(
            box["height"] / (0.173 if expanded else 0.094),
            box["width"] / (0.27 if expanded else 0.13),
        )
        return (
            box["x"] + box["width"] / 2 + scale * dot(offset, right),
            box["y"] + box["height"] / 2 - scale * dot(offset, up),
        )

    key = project([0.0693, 0.057, -0.0185])
    p.mouse.click(*key)
    expect(p.locator('[data-part="key_1_ridged"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(p.locator("#key1")).to_have_attribute("aria-pressed", "false")
    # A camera drag starting on a key must not fire another press.
    p.mouse.move(*key)
    p.mouse.down()
    p.mouse.move(key[0] + 50, key[1] + 35, steps=6)
    p.mouse.up()
    expect(p.locator("#key1")).to_have_attribute("aria-pressed", "false")
    p.locator('[data-view="hero"]').click()
    p.evaluate("window.scrollTo(0,0)")
    p.wait_for_timeout(1800)
    wheel = project([0.0918, 0.028, 0.002], "hero")
    p.mouse.click(*wheel)
    status("SYSTEM")
    p.mouse.move(*wheel)
    p.mouse.wheel(0, -90)
    expect(p.locator("#gain")).to_have_text("52")
    p.mouse.down()
    p.mouse.move(wheel[0] + 24, wheel[1], steps=6)
    p.mouse.up()
    expect(p.locator("#gain")).to_have_text("56")
    status("SYSTEM")
    p.locator('[data-view="exploded"]').click()
    p.evaluate("window.scrollTo(0,0)")
    p.wait_for_timeout(1800)
    key2 = project([0.0813 + 0.010, 0.057 + 0.026, -0.0185 - 0.003], "exploded")
    p.mouse.click(*key2)
    expect(p.locator("#timebase")).to_have_text("0.5×")
    lever = project([0.056 + 0.003, 0.061 + 0.023, -0.0162 - 0.002], "exploded")
    p.mouse.click(*lever)
    status("SAFE LOCK")
    p.mouse.move(*lever)
    p.mouse.down()
    p.mouse.move(lever[0] - 20, lever[1], steps=4)
    p.mouse.up()
    status("SYSTEM")
    p.set_viewport_size({"width": 390, "height": 844})
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.close()

    context.add_init_script(MOCK_PORT)
    p = open_page()
    p.locator("#bench > summary").click()
    click("connect")
    expect(p.locator("#serial-status")).to_have_text("USB 已连接")
    click("ping")
    p.wait_for_function("tx.some(t => JSON.parse(t).type === 'ping')")

    def rx(frame):
        p.evaluate("s => rx(s)", json.dumps(frame, separators=(",", ":")) + "\n")

    event = lambda name, value: rx(
        {"v": 1, "type": "event", "name": name, "value": value}
    )
    p.evaluate("rx('garbage\\n')")
    rx({"v": 1, "type": "pong", "pins_ok": True})
    status("USB")
    event("wheel_press", 1)
    status("SYSTEM")
    event("key1_short", 1)
    expect(p.locator("#key1")).to_have_attribute("aria-pressed", "true")
    event("wheel_delta", -1)
    expect(p.locator("#gain")).to_have_text("48")
    event("toggle_mute", 1)
    status("SAFE LOCK")
    event("wheel_press", 1)
    event("toggle_mute", 0)
    status("SYSTEM")
    rx(
        {
            "v": 1,
            "type": "telemetry",
            "seq": 42,
            "cpu": 1,
            "gpu": None,
            "ram": 22,
            "net_rx": 9,
            "net_tx": 10,
            "ai_state": "busy",
            "ai_label": "BENCH",
            "mute_req": True,
        }
    )
    status("SAFE LOCK")
    status_locator = p.locator("#live-view")
    expect(status_locator).to_contain_text("SYSTEM", timeout=6000)
    click("stream")
    p.wait_for_function("tx.filter(t=>JSON.parse(t).type==='telemetry').length>=2")
    click("connect")
    expect(p.locator("#serial-status")).to_contain_text("离线")
    assert p.evaluate("closedPort")
    p.close()
    context.close()
    assert not errors, errors
    assert not external, external
    print(
        "Chromium production verification passed: console.error=0, pageerror=0, external requests=0, new WebGL buffers during explosion=0"
    )


if __name__ == "__main__":
    SHOTS.mkdir(exist_ok=True)
    handler = partial(QuietHTTP, directory=ROOT / "web" / "dist")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH"),
                    args=[
                        "--use-fake-device-for-media-stream",
                        "--enable-unsafe-swiftshader",
                    ],
                )
                try:
                    verify(browser, "http://127.0.0.1:" + str(server.server_port))
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join()
