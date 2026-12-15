"""Run the same task against a local Bridge with Godot 4 and Chromium."""
import argparse
import json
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
from zipfile import ZipFile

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
        report = json.loads((folder / sid / "bridge.json").read_text(encoding="utf8"))
        source = report.get("lsl_source_id", sid)
        streams = resolve_byprop("source_id", source, timeout=8)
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


def verify_study(args, folder, origin, port, env):
    fixture = RULES.with_name("study_tools.json")
    spec = json.loads(fixture.read_text(encoding="utf8"))
    result = subprocess.run([args.godot, "--headless", "--path", str(ROOT / "psygodot"),
                             "--script", "tests/runtime/test_study.gd", "--", str(fixture),
                             str(folder), str(port)], env=env, timeout=30, check=True,
                            capture_output=True, text=True, encoding="utf8")
    require("SCRIPT ERROR" not in result.stderr and "failures: 0" in result.stdout,
            result.stderr + result.stdout)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel, headless=True)
        page = browser.new_context().new_page()
        page.set_default_timeout(6000)
        page.goto(origin + "/example/study.html")
        page.click("#play")
        page.click("#stop")
        page.click("#tools")
        page.fill("[name=subject]", "A")
        require(page.is_checked("[name=enabled]") and page.is_hidden("[name=token]"), "Sub ID opt-in")
        page.check("[name=blocks]")
        page.select_option("[name=driver]", "mock")
        page.get_by_text("Advanced", exact=True).click()
        page.check("[name=external]")
        page.fill("[name=port]", str(port))
        page.fill("[name=token]", env["PSY_TOKEN"])
        page.check("[name=record]")
        page.click("[name=check]")
        page.locator("#settings [role=status]", has_text="--obs").wait_for()
        require(page.is_checked("[name=record]"), "Silently dropped video request")
        page.uncheck("[name=record]")
        page.click("[name=check]")
        page.locator("#settings [role=status]", has_text="Mock · no hardware").wait_for()
        require(not list(folder.glob("test_web_*")), "Readiness check opened a session")
        page.get_by_text("Event markers", exact=True).click()
        page.fill("[name=code]", "88")
        page.click("[name=send]")
        page.get_by_text("Mock · simulated code 88. No hardware output.").wait_for()
        page.click("[name=done]")
        page.get_by_text("Study Tools · LOG + MOCK").wait_for()
        require(not list(folder.glob("web_*")), "Done started recording")
        page.click("#play")
        page.click("#pause")
        page.click("#pause")
        page.click("#stop")
        page.click("#tools")
        page.get_by_text("Sessions", exact=True).click()
        page.locator("[data-history] summary").click()
        page.locator("[data-history] button").first.wait_for()
        sid, = folder.glob("web_*")
        for button in page.locator("[data-history] button[title$='.json'], [data-history] button[title$='.jsonl']").all():
            with page.expect_download() as download:
                button.click()
            artifact = download.value
            artifact.save_as(sid / artifact.suggested_filename)
        page.reload()
        page.click("#tools")
        page.get_by_text("Sessions", exact=True).click()
        page.locator("[data-history] summary").click()
        with page.expect_download() as download:
            page.get_by_text("Export ZIP", exact=True).click()
        require(download.value.suggested_filename == sid.name + ".zip", "Wrong ZIP name")
        with ZipFile(download.value.path()) as bundle:
            expected = {sid.name + "_session_manifest.json", sid.name + "_raw_events.jsonl",
                        "marker_config.json", "marker_requests.jsonl", "clock_pairs.jsonl"}
            require(set(bundle.namelist()) == expected, "Missing export files")
            for name in expected:
                require(bundle.read(name) == (sid / name).read_bytes(), f"Recovery mismatch for {name}")
        page.on("dialog", lambda dialog: dialog.accept())
        page.get_by_text("Remove local copy", exact=True).click()
        page.locator("[data-history] summary").wait_for(state="detached")
        page.reload()
        page.click("#tools")
        page.get_by_text("Sessions", exact=True).click()
        page.get_by_text("No recordings yet.", exact=True).wait_for()
        # Keep a second page on the same origin while the writer owns a session.
        reader = page.context.new_page()
        reader.goto(origin + "/example/study.html")
        active_id = page.evaluate("""async () => {
            const {StudyTools} = await import('/src/index.js')
            window.writer = new StudyTools({game_name: 'concurrent'})
            await writer.apply({participant_label:'QA'})
            const session = await writer.play()
            for (let n=0; n<256; n++) session.log('gameplay', 'tick', {n})
            return session.id
        }""")
        page.wait_for_function("""async () => {
            const {readRun} = await import('/src/archive.js')
            return (await readRun(writer.session.id)).length >= 2
        }""")
        protected = reader.evaluate("""async id => {
            const {StudyTools} = await import('/src/index.js')
            window.viewer = new StudyTools({game_name:'concurrent'})
            if ((await viewer.savedRuns()).length) return false
            try { await viewer.forget(id) } catch (error) { return error.message.includes('another tab') }
            return false
        }""", active_id)
        require(protected, "Active session removable from a second tab")
        page.evaluate("async () => { await writer.stop() }")
        recovered = reader.evaluate("""async () => {
            const [run] = await viewer.savedRuns()
            const saved = await viewer.restore(run)
            return saved.manifest.recording.complete && saved.rows.length === 258
        }""")
        require(recovered, "Incomplete recovered session")
        browser.close()
    sessions = list(folder.glob("*/*_session_manifest.json"))
    require(len(sessions) == 2, "Expected one run per SDK")
    for manifest in sessions:
        directory = manifest.parent
        catalog = read(directory / "marker_config.json", "marker_config")
        require(catalog["rules"][:3] == spec["common_rules"], "Unexpected common rules")
        summary = check(directory, rules=catalog)
        print(summary)
        require(summary["codes"] == spec["mock_codes"], "Unexpected codes")
        events = rows(next(directory.glob("*_raw_events.jsonl")), "event")
        tags = [r["event_tag"] for r in events if r["event_type"] in ("gameplay", "block")]
        require(tags == spec["scenarios"][1]["tags"], "Unexpected study transitions")
        for path in directory.iterdir():
            if path.suffix in (".json", ".jsonl"):
                require(env["PSY_TOKEN"] not in path.read_text(encoding="utf8"), "Credential in output")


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
        if args.study_tools:
            return verify_study(args, folder, origin, port, env)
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
    parser.add_argument("--study-tools", action="store_true", help="Check Study Tools with Mock")
    options = parser.parse_args()
    if options.study_tools and options.driver != "mock":
        parser.error("--study-tools requires --driver mock")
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
