"""Run the same task against a local Bridge with Godot 4 and Chromium."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import time

from playwright.sync_api import sync_playwright

from check import check, read, rows, require


ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "psyspec/examples/marker_config.json"


def receive_lsl(folder):
    from pylsl import StreamInlet, resolve_byprop

    captured = {}
    for _ in range(2):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            pending = [path.parent.name for path in folder.glob("*/bridge.json")
                       if path.parent.name not in captured]
            if pending:
                break
            time.sleep(0.05)
        require(pending, "Waiting for new LSL session")
        sid = pending[0]
        streams = resolve_byprop("source_id", sid, timeout=8)
        require(len(streams) == 1, f"No unique stream for {sid}")
        inlet = StreamInlet(streams[0])
        inlet.open_stream(timeout=3)
        captured[sid] = []
        for i in range(5):
            sample, _ = inlet.pull_sample(timeout=4)
            require(sample, f"Missing LSL sample {i} in {sid}")
            captured[sid].append(sample[0])
        inlet.close_stream()
    return captured


def run(args, folder, http):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = "http://127.0.0.1:" + str(http.server_port)
    token = secrets.token_urlsafe()
    env = dict(os.environ, PSY_TOKEN=token)
    command = [sys.executable, "-m", "psybridge", "--port", str(port), "--origin", origin,
               "--output", str(folder), "--driver", args.driver]
    service = subprocess.Popen(command, cwd=ROOT / "psybridge", env=env, stdout=subprocess.PIPE)
    pool = ThreadPoolExecutor(1)
    try:
        received = pool.submit(receive_lsl, folder) if args.driver == "lsl" else None
        require(service.stdout.readline().startswith(b"ws://"), "Bridge did not start")
        godot = subprocess.run([args.godot, "--headless", "--path", str(ROOT / "psygodot"),
                                "--script", "tests/runtime/test_lab.gd", "--", str(RULES),
                                str(folder), str(port), args.driver], env=env, timeout=30,
                               check=True, capture_output=True, text=True, encoding="utf8")
        print(godot.stdout)
        require("SCRIPT ERROR" not in godot.stderr, godot.stderr)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=args.channel, headless=True)
            page = browser.new_page()
            page.goto(origin + "/example/")
            sid, files = page.evaluate("""async ({rules, options}) => {
                const {Session} = await import('/src/index.js')
                const s = new Session({game_name: rules.game_name, marker_config: rules})
                await s.start(options)
                s.beginBlock()
                s.startScope('episode', 'round')
                s.startScope('probe', 'target')
                for (const hit of [true, false, true]) s.logWithMarker('gameplay', 'response', {hit})
                s.endScope('probe')
                s.endScope('episode')
                s.endBlock(true)
                s.beginBlock()
                await s.syncPulse()
                const closing = s.end()
                await new Promise(resolve => setTimeout(resolve, 50))
                try {
                    s.logWithMarker('gameplay', 'response', {hit:true})
                    throw new Error('Late marker accepted')
                } catch (e) {
                    if (e.message !== 'Session is not active') throw e
                }
                await closing
                return [s.id, s.files()]
            }""", dict(rules=read(RULES, "marker_config"),
                       options=dict(token=token, driver=args.driver, port=port, pulses=True)))
            browser.close()
        for name, content in files.items():
            (folder / sid / name).write_text(content, encoding="utf8")
        sequences = []
        sessions = list(folder.glob("*/*_session_manifest.json"))
        require(len(sessions) == 2, "Expected one run from each client")
        for m in sessions:
            result = check(m.parent, rules=read(RULES, "marker_config"))
            print(result)
            require(result["codes"] == [241, 17, 17, 243, 242], "Marker order mismatch")
            if received:
                observed = received.result(timeout=8)[result["session_id"]]
                require(result["codes"] == observed, f"LSL data mismatch: {observed}")
                print("LSL inlet:", observed)
            events = rows(next(m.parent.glob("*_raw_events.jsonl")), "event")
            sequences.append([{k: v for k, v in event.items()
                               if k not in ("timestamp_usec", "session_elapsed_usec")} for event in events])
        require(sequences[0] == sequences[1], "SDK event semantics disagree")
    finally:
        service.terminate()
        service.wait()
        pool.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default=os.getenv("GODOT_PATH", "godot"))
    parser.add_argument("--channel", default="chrome", help="Playwright browser channel")
    parser.add_argument("--driver", choices=["mock", "loop", "lsl"], default="mock")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 0),
                                 partial(SimpleHTTPRequestHandler, directory=ROOT / "psyweb"))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        if options.output:
            options.output.mkdir(parents=True, exist_ok=False)
            run(options, options.output.resolve(), server)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                run(options, Path(tmp), server)
        print("PASS: same event sequence, marker codes, source links and clock observations")
    finally:
        server.shutdown()
        server.server_close()
