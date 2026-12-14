"""Check a completed session. No runtime SDK or lab equipment required."""
import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError


schema = json.loads(Path(__file__).with_name("contract.json").read_text(encoding="utf8"))
validators = {k: Draft202012Validator({**schema, "$ref": "#/$defs/" + k})
              for k in schema["$defs"]}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def read(path, kind):
    value = json.loads(path.read_text(encoding="utf8"))
    validators[kind].validate(value)
    return value


def rows(path, kind):
    with path.open(encoding="utf8") as stream:
        for index, line in enumerate(stream, 1):
            value = json.loads(line)
            try:
                validators[kind].validate(value)
            except ValidationError as exc:
                raise ValueError(f"{path.name}:{index} {exc.message}") from exc
            yield value


def matches_event(selector, event):
    for path, expected in selector.items():
        value = event
        for key in path.split("."):
            if not isinstance(value, dict) or key not in value:
                return False
            value = value[key]
        if value != expected or isinstance(value, bool) != isinstance(expected, bool):
            return False
    return True


def rule_for(rules, event):
    matches = [rule for rule in rules["rules"] if matches_event(rule["match"], event)]
    require(len(matches) == 1, "Expected one rule for " + event["event_id"])
    return matches[0]


def check_replay(profile, events):
    step = profile.get("step_usec")
    require(type(step) in (int, float) and 0 < step < float("inf") and
            isinstance(profile.get("initial_state"), dict) and profile.get("seed") is not None and
            all(isinstance(profile.get(k), str) and profile[k] for k in ("state_schema", "input_map")),
            "Invalid draft-1 replay metadata")
    tick = 0
    pending = False
    initial = False
    for row in events:
        tag, data = row["event_tag"], row["payload"]
        if tag == "input_step":
            tick += 1
            require(not pending and row["event_type"] == "input" and type(data.get("tick")) is int
                    and data["tick"] == tick and isinstance(data.get("actions"), list),
                    f"Invalid input step at tick {tick}")
            pending = True
        elif tag == "frame_sample":
            require((pending or (tick == 0 and not initial)) and row["event_type"] == "frame"
                    and type(data.get("tick")) is int and data["tick"] == tick,
                    f"Invalid state at tick {tick}")
            pending = False
            initial = True
    require(tick and not pending, "Missing simulation steps or samples")


def check(directory, bridge=None, rules=None):
    manifests = list(directory.glob("*_session_manifest.json"))
    require(len(manifests) == 1, "Select one SDK session folder")
    manifest = read(manifests[0], "manifest")
    sid = manifest["session_id"]
    require(manifests[0].name == sid + "_session_manifest.json", "Manifest name / session mismatch")
    recording = manifest["recording"]
    require(recording["complete"] and recording["status"] == "closed", "Incomplete recording")
    events = {}
    active = {}
    lifecycle = []
    previous = 0
    for event in rows(directory / (sid + "_raw_events.jsonl"), "event"):
        eid, tag = event["event_id"], event["event_tag"]
        require(eid not in events, "Duplicate " + eid)
        elapsed = event["session_elapsed_usec"]
        require(previous <= elapsed == event["timestamp_usec"] - manifest["time_origin_usec"],
                "Invalid time at " + eid)
        previous = elapsed
        if event["event_type"] == "session" and tag in ("session_start", "session_end"):
            lifecycle.append((tag, len(events)))
            if tag == "session_start":
                require(elapsed == 0, "Session must start at zero")
        for scope, key in (("block", "block_index"), ("episode", "episode_id"), ("probe", "probe_id")):
            if event["event_type"] == scope and tag == scope + "_start":
                require(key not in active and key in event, f"Bad {scope} start at {eid}")
                active[key] = event[key]
            require(event.get(key) == active.get(key), f"Invalid {scope} at {eid}")
            if event["event_type"] == scope and tag == scope + "_end":
                require(key in active, f"Unpaired {scope} end")
                del active[key]
        if event["event_type"] == "session" and tag == "session_end":
            reason = event["payload"].get("reason")
            detail = manifest.get("transport", {}).get("reason")
            require(reason not in ("shutdown", "interrupted", "open_failed", "aborted", "cancelled"),
                    f"Incomplete session: {detail or reason}")
        if event["event_type"] == "marker":
            marker = event["payload"]["marker"]
            source = events.get(marker["linked_event_id"])
            require(marker["driver"] == "mock" and source and
                    source["timestamp_usec"] == event["timestamp_usec"],
                    "Invalid offline marker at " + eid)
            if rules:
                rule = rule_for(rules, source)
                require(marker["code"] == rule["code"] and marker["label"] == rule["id"],
                        "Offline marker rule mismatch at " + eid)
        events[eid] = event

    require(lifecycle == [("session_start", 0), ("session_end", len(events) - 1)] and not active,
            "Invalid session boundaries or unclosed scopes")
    require(recording["written_events"] == len(events) == recording["accepted_events"] and
            not any(recording[k] for k in ["write_error", "dropped_events", "dropped_samples"]),
            "Recording statistics mismatch")
    meta = manifest["metadata"]
    profile = meta.get("replay")
    if isinstance(profile, dict) and profile.get("version") == "draft-1":
        check_replay(profile, events.values())
    if rules:
        require(rules["game_name"] == manifest["game_name"] and meta["event_catalog"] == {
            "id": rules["catalog_id"], "version": rules["catalog_version"]}, "Wrong catalog")
    result = {"session_id": sid, "events": len(events), "sdk": meta["sdk"]}
    if "equipment" not in meta:
        require(bridge is None and "transport" not in manifest, "Unexpected equipment")
        return result

    transport = manifest["transport"]
    require(transport["status"] == "closed" and not transport["pending"], "Interrupted or pending")
    cfg = meta["equipment"]
    bridge = bridge or directory
    report = read(bridge / "bridge.json", "bridge")
    require(report["session_id"] == sid and report["status"] == "closed" and
            report["driver"] == cfg["driver"] == transport["driver"] and
            report["source_clock"] == meta["clock_id"] and
            report.get("catalog") == meta.get("event_catalog"), "Wrong Bridge session or configuration")
    pulses = {eid: row["payload"] for eid, row in events.items()
              if row["event_type"] == "media" and row["event_tag"] == "sync_pulse"}
    if cfg["record"] or cfg.get("pulses"):
        labels = [pulse["label"] for pulse in pulses.values()]
        expected = [241] + [243] * (len(labels) - 2) + [242]
        require(labels[:1] == ["start"] and labels[-1:] == ["end"] and
                [pulse["code"] for pulse in pulses.values()] == expected, "Invalid pulse sequence")
        if "validation_pulses" in meta:
            require(len(labels) == 2 + meta["validation_pulses"], "Missing validation pulses")
    if cfg["record"]:
        obs = report["obs"]
        video = bridge / obs["video"]
        require(obs["status"] == "archived" and video.is_file() and video.stat().st_size > 0,
                "Missing or empty recording")
    pairs = list(rows(directory / "clock_pairs.jsonl", "clock_pair"))
    require(len(pairs) >= 2, "Missing opening or closing clock observation")
    # Two back-to-back requests can share a browser clock tick.
    require(all(a["t0_usec"] <= b["t0_usec"] and a["t1_usec"] <= b["t1_usec"] and a != b
                for a, b in zip(pairs, pairs[1:])),
            "Duplicate or unordered clock observations")
    for p in pairs:
        require(p["session_id"] == sid and p["clock_id"] == report["clock_id"] and
                p["source_clock"] == meta["clock_id"] and p["t3_usec"] >= p["t0_usec"]
                and p["t2_usec"] >= p["t1_usec"], "Invalid clock pair")
    counts = transport["counts"]
    require(not any(counts[k] for k in ["unknown", "suppressed", "failed", "rejected"]),
            "Transport reported missing or rejected requests")

    def audit(path):
        records = {}
        if not path.exists() and counts["sent"] == 0:
            return records
        for packet in rows(path, "message"):
            require(packet["session_id"] == sid, "Cross-session packet")
            records.setdefault(packet["request_id"], []).append((packet["type"], packet["body"]))
        return records

    sent = audit(directory / "marker_requests.jsonl")
    received = audit(bridge / "markers.jsonl")
    require(sent == received, "Client and Bridge audit trails disagree")
    require(list(sent) == list(received), "Client and Bridge marker order differs")
    require(len(sent) == counts["sent"] == report["counts"].get("accepted", 0), "Marker count mismatch")
    expected = "simulated" if cfg["driver"] in ("mock", "loop") else "driver_returned"
    totals = report["counts"]
    require(totals.get(expected, 0) == len(sent) and
            not any(v for k, v in totals.items() if k not in ("accepted", expected)),
            "Unexpected Bridge terminal counts")
    codes = []
    seen = set()
    sources = []
    for rid, trail in sent.items():
        require([kind for kind, _ in trail] == ["marker.request", "marker.accepted", "marker.result"],
                "Missing, extra or unsuccessful response for " + rid)
        request, ack, reply = [body for _, body in trail]
        event = events[request["event_id"]]
        require(event["event_id"] not in seen and request["event_tag"] == event["event_tag"]
                and request["clock_id"] == meta["clock_id"]
                and request["requested_usec"] >= request["source_usec"] == event["timestamp_usec"],
                "Source mismatch for " + rid)
        seen.add(event["event_id"])
        sources.append(event["event_id"])
        if event["event_id"] in pulses:
            require(request["code"] == event["payload"]["code"], "Incorrect pulse code")
        elif rules:
            rule = rule_for(rules, event)
            require(rule["code"] == request["code"], "Marker rule mismatch")
        require(reply["driver"] == cfg["driver"] and reply["status"] == expected and
                ack["clock_id"] == reply["clock_id"] == report["clock_id"] and
                ack["received_usec"] <= reply["send_started_usec"] <= reply["send_returned_usec"],
                "Invalid driver result for " + rid)
        codes.append(request["code"])
    if cfg["driver"] != "none":
        require(pulses.keys() <= seen, "Missing sync marker")
        if pulses:
            require(sources[0] == next(iter(pulses)) and sources[-1] == next(reversed(pulses)),
                    "Markers outside sync anchors")
    result.update(driver=cfg["driver"], codes=codes, clock_pairs=len(pairs))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("session", type=Path)
    p.add_argument("--bridge", type=Path, help="Separate Bridge session folder")
    p.add_argument("--rules", type=Path, help="Validate a marker configuration alongside the session")
    args = p.parse_args()
    try:
        rules = read(args.rules, "marker_config") if args.rules else None
        print(json.dumps(check(args.session, args.bridge, rules)))
    except (KeyError, OSError, ValueError, ValidationError) as exc:
        p.exit(1, f"FAIL: {exc}\n")
