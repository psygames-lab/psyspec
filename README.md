<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/psygames-lab/.github/main/profile/assets/marks/dark/psyspec.png">
    <img align="absmiddle" src="https://raw.githubusercontent.com/psygames-lab/.github/main/profile/assets/marks/psyspec.png?v=2" width="56" height="56" alt="">
  </picture>
  PsySpec
</h1>

[简体中文](README.zh-CN.md) · [Website](https://psygames-lab.github.io/) · [PsyGames Lab](https://github.com/psygames-lab) · [Architecture](https://github.com/psygames-lab/.github/blob/main/profile/README.md#architecture) · [JSON Schema](contract.json) · [Marker rules](examples/marker_config.json) · [Review notes](REVIEW.md)

PsySpec defines file format `0.2.0` and WebSocket protocol `0.1`. The SDKs and Bridge run independently. Check the saved files after a session or run the same task in both engines to compare results.

[Study Tools](STUDY_TOOLS.md) defines the design rules, shared event semantics and [new game checklist](STUDY_TOOLS.md#new-game-checklist). The [shared examples](examples/study_tools.json) cover opt-in marker rules, conflicts and pause behavior.

[State and input replay](REPLAY.md) describes the optional replay data and the shared SDK example.

## Session filenames

Use a pseudonymous Sub ID only. New SDKs use a shared stem such as `gd_sub-S012_pacman-godot_20261215-143020_a081bc267e` or `web_sub-S012_pacman-canvas_20261215-143020_1c71240a93`. The stem contains the platform, participant code, game, local start time and a random suffix. Safe filename components retain letters, numbers, underscores and hyphens. The display code is limited to 20 characters and the game to 18. Use the full manifest values and timestamps for analysis.

The stem is the session ID and names the directory, raw event log, manifest, browser ZIP and Bridge movie (`<session_id>_gameplay.<extension>`). Keep fixed names for the marker catalog, receipts and clock pairs inside each run. Older IDs and videos remain valid. Read the movie from `bridge.json` → `obs.video`. Update PsyBridge before using readable IDs with LSL. New Bridge releases advertise a random `lsl_source_id` and older ones advertise the session ID.

## Check a session

1. Run the [PsyWeb demo](https://github.com/psygames-lab/psyweb#try-the-demo) or [Godot example](https://github.com/psygames-lab/psygodot#record-a-session). For behavioral data alone, skip pairing.
2. For device sessions, start [PsyBridge](https://github.com/psygames-lab/psybridge) with `mock`. Enter the pairing code in the web demo or Godot calibration scene. Use one client at a time.
3. End the session. In Chrome select **Save to folder**. In the calibration scene select **Open session folder**. Match this folder to the one printed after `Active` by Bridge.

From this repository, replace the paths with the two session directories.

```sh
python -m pip install -r requirements.txt
python check.py "SDK_SESSION_DIR" --bridge "BRIDGE_SESSION_DIR"
```

Omit `--bridge` and its path if the files share one directory or the run used no equipment. For the web demo, append `--rules examples/marker_config.json` to check the catalog and marker assignments.

| Run | Expected `codes` |
|---|---|
| Behavior only | Field absent |
| Web demo with mock, Hit → Miss → Hit | `241, 17, 17, 242` |
| Godot calibration with mock | `241, 243, 243, 243, 243, 243, 242` |

Exit status 0 indicates that the software records agree. Physical synchronization requires separate measurements.

### Troubleshooting

| Symptom | What to check |
|---|---|
| Missing `bridge.json` | Point `--bridge` to the directory ending in the session ID. If downloading individual SDK files, keep the original names and group one run per folder. |
| `Incomplete recording` | Inspect `recording` in the manifest. Check browser sampling errors or Godot output permissions and disk space. |
| `Incomplete session` or `Interrupted or pending` | Compare `transport.reason` with `reason` in `bridge.json`. For example, `obs_paused` means only part of the run was recorded. |
| Different marker counts, order or sources | Check the session IDs. Preserve both logs, resolve the connection or driver error and recalibrate in a new session. Never replay the original markers. |

## Verify both SDKs

Clone `psyspec`, `psygodot`, `psyweb` and `psybridge` into sibling directories. Use Python 3.11+, Chrome and Godot 4.6.2. Set `GODOT_PATH` or pass `--godot` with the executable path. Run these PowerShell commands in `psyspec/`. On macOS or Linux, substitute `.venv/bin/python` for `.\.venv\Scripts\python`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt playwright -e "../psybridge[devices]"
.\.venv\Scripts\python verify_clients.py --output output/first
```

Use a fresh output directory or omit `--output` for temporary files. The verifier runs a local service and web server on temporary ports, then drives Godot and Chrome through the same blocks, probes and responses. It compares event order, non-time fields, source references and marker logs. Expect 18 events and `241, 17, 17, 243, 242` in each run.

For Study Tools, run `python verify_clients.py --study-tools` in that environment. This separate Mock test drives the Godot controller and the browser panel, downloads the browser session, checks both mappings and expects 13 events with codes `241, 10, 11, 12, 242`. Test marker 88 stays in its own Bridge session.

Use `--driver loop` for a serial software loop or `--driver lsl` to compare the five markers against a separate LSL receiver.

## Protocol

[contract.json](contract.json) validates WebSocket messages by default. Reference individual definitions with `#/$defs/<name>`.

| Definition | Meaning |
|---|---|
| `event`, `manifest` | `<sid>_raw_events.jsonl` and `<sid>_session_manifest.json`. Use one session per directory. Source timestamps are nondecreasing integer microseconds. Subtract the manifest origin to get elapsed time. |
| `marker_config` | Explicit marker calls match rules against the event and its payload. Dotted paths traverse an object's own keys. Array indexing is unsupported. Booleans and numbers are distinct. With pulses, reserve 241 for start, 242 for end and 243 for checks. |
| `message` | One JSON object per message at `ws://127.0.0.1:18761/v1`, up to 16 KiB. SDK and service write `marker_requests.jsonl` and `markers.jsonl` respectively. Pairing credentials stay out of both logs. |
| `clock_pair` | In `clock_pairs.jsonl`, t0 and t3 use the SDK clock, t1 and t2 the Bridge clock. The SDK requests observations at both ends and every five seconds. Align the clocks before comparing timestamps. |
| `bridge` | `bridge.json` summarizes device output and recording. Assess behavioral completeness, transport, recording and acquisition separately. |

### Session lifecycle

[Device session diagram](https://github.com/psygames-lab/psybridge#how-a-session-works)

For a readiness check, include an optional `check` object in the authenticated `hello` body, for example `{"driver":"mock","record":true}`. The optional `hello.ok.body.check` reports `ready` or a device error. A missing result means readiness is unknown. This check sends no markers, starts no recording and creates no session. LSL consumer checks still happen during session opening.

1. Pair with `hello`, request a driver and recording options with `session.open`, then wait for `session.ready` before presenting the task. The client uses `clock.ping` and `clock.pong` to collect clock observations.
2. Identify events within the session and requests within the connection. Different events may share a code. Repeating a marker request with identical content and ID returns its existing status.
3. Expect `marker.request → marker.accepted → marker.result` or `marker.rejected`. Each client limits pending requests to 256. The service queues up to 256 markers. A local queue rejection produces `local.rejected` without sending a request. Failures, rejections, pending requests, missing sources and interruptions fail verification. Clients do not resend automatically.
4. Stop input and frame sampling, close open probes, episodes and blocks, emit the closing anchor if enabled and send `session.close`. Bridge drains its queue, releases devices, archives any recording and replies with `session.closed`. The client closes the connection.
