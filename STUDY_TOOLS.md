# Study Tools

**Game First, Research Ready**

Real games. Natural behavior. Scientific data.

This is the design guide for new PsyGames Lab games. PsyGodot and PsyWeb provide optional controllers and native views. The [shared examples](examples/study_tools.json) define the opt-in rules, reserved codes, block order and Mock sequence used by both SDKs. They introduce no new wire messages.

## What belongs where

Give every game the same recording behavior and freedom to design its own screen. A game can use the SDK's default view, theme individual controls or supply its own view. All three paths use the same controller within that SDK.

```mermaid
flowchart TD
    Spec["PsySpec · behavior, event definitions and test cases"]
    Spec -.-> G["PsyGodot · Study Tools"]
    Spec -.-> W["PsyWeb · Study Tools"]
    Native["Godot game · UI, rules and catalog"] --> G
    Browser["Web game · UI, rules and catalog"] --> W
    G --> Files["Session files"]
    W --> Files
    G -->|Optional| B["PsyBridge"]
    W -->|Optional| B
    B --> D["OBS and marker outputs"]
```

| Owner | Responsibility |
|---|---|
| PsySpec | Define the workflow, common event meanings, marker rules and cross-engine acceptance examples. Keep the [data contract](contract.json) and [replay guide](REPLAY.md) authoritative. |
| PsyGodot and PsyWeb | Each SDK implements the same controller behavior in its own language. Own settings validation, device readiness, session transitions, catalog checks, receipts, save status and available replay actions. Provide optional native controls for study settings, markers and session history. |
| Game | Own the menu, theme, language, input navigation, game boundaries and catalog. Supply state capture and rendering when supported. Define which events are meaningful and when they happen. |
| PsyBridge | Authenticate device access, check readiness, manage OBS and marker drivers, and return delivery results. |

The controller works without a screen. A custom view submits choices and renders the controller's state. It never implements a second connection, file writer or marker sender. The game reports a pause when gameplay actually pauses, regardless of which button caused it. The controller applies the study's block policy.

A default view groups work into **Study** (ID, capture modes, blocks and readiness), **Event markers** (mapping, reset and isolated tests) and **Sessions** (history, files and review). A game can present these as tabs, panels or an equivalent native flow. Hide unsupported actions or explain their prerequisites. Keep the first-level entry, status and stop action easy to find.

## Player and researcher experience

1. **Play immediately.** Put Study Tools on the main menu alongside Play and Options. Fresh launches have capture off. Ordinary play works without a form, lab process, device connection or research output. Keep an arcade nickname or save profile separate from Sub ID.
2. **Configure after consent.** An operator enters a pseudonymous Sub ID to enable the gameplay log. Video and markers remain separate opt-ins. Clearing the ID disables capture. Behavior only retains the ID and log and disables video and marker output. Never include setup text or credentials in the input trace.
3. **Check before play.** Expose only supported options. Show progress, the device that failed and a recovery action. Distinguish Mock, ready, waiting for a receiver and unavailable. A check must not create a participant session, record video or send a marker. Explicit test sends use an isolated test ID.
4. **Apply and return.** Done validates and returns to the menu. Mark Study Tools as configured with text or an icon plus the selected modes. Configuration, readiness and active recording are distinct. Never silently downgrade requested video or hardware output to behavior only or Mock.
5. **Start from play.** The game's normal start action opens one enabled session. Confirm requested outputs before the first measured action. Show a visible log or recording indicator and an accessible stop action. Allow cancellation during preparation. A new life, level or pause need not start a new session.
6. **Finish visibly.** On stop, finalize once and return to the game menu. Report the log, video and device results separately. Mark interrupted or incomplete data. List sessions by Sub ID, local time, mode and outcome. Offer files or export and only the [replay capabilities](REPLAY.md) supported by that recording. Playback must never emit live markers or write a new participant session.

Windows games first discover PsyBridge Desktop and otherwise start a private local service. Stop only a service the game owns. Browser games try the loopback listener and offer a user-initiated `psybridge://start` link when it is unavailable. Desktop asks the operator to trust the precise browser origin. Reserve Advanced for a manually configured service. Behavior-only capture works independently.

### Desktop handshake

The existing v0.1 `hello` carries `driver` and optional window information. A PsyWeb Desktop request sets `desktop: true` and omits the token. The service checks the WebSocket Origin and loopback Host, remembers approved origins and disconnects revoked clients. A native client reads the port and ephemeral token from `%LOCALAPPDATA%/PsyBridge/desktop.json`. Only authenticated native clients may specify `game` and a game-owned `output` folder. Keep connection credentials out of exported data.

For automatic video, PsyWeb tags the visible window title with `PsyWeb-<UUID>` and sends the tag in `window`. PsyGodot supplies a native window handle. A headless probe checks only OBS availability. Validate the target again at session open, refuse ambiguous or missing targets and restore the previous scene when done. Only a manually configured external service uses its existing OBS scene.

## Common events and marker codes

An event describes an observation. A marker is an optional output linked to that observation. A numeric code is meaningful within a versioned mapping. An access key authorizes a connection and has no event meaning.

| Scope | Semantics | Output policy |
|---|---|---|
| SDK lifecycle | `session_start` and `session_end` bound the log. `block_start`, `block_end`, `break_start` and `break_end` bound study intervals. | Log the relevant boundaries. They do not automatically require EEG codes. |
| Synchronization | `media/sync_pulse` identifies a start, end or check anchor. | The SDK owns 241 for start, 242 for end and 243 for checks. Keep all three out of new game mappings. An anchor is separate from the first playable frame. |
| Shared gameplay | `gameplay/round_start` marks the start of a playable round. `gameplay/pause` and `gameplay/resume` mark entry into and exit from a gameplay pause. | Opt in only where these transitions exist. New catalogs may adopt Pacman's defaults 10, 11 and 12. A menu opening or focus change alone does not imply a pause. |
| Game events | A pickup, a rhythm judgment or another game-defined action needs a game-specific trigger and payload. | Select only study-relevant events. Keep continuous state and raw input in the log by default. |

**Example.** In Pacman, Play opens the session. The first start or direction input begins a round. With pause splitting enabled, a pause ends the block and starts a break. Resume ends that break and begins another block in the same session. With splitting disabled, pause and resume remain observable. A song-based game may use one song per block and keep pauses inside it.

**Compatibility.** Pacman uses code 12 for `resume`. GDTaiko uses 12 for `player_response` with `payload.source = manual`. Preserve both. Compare studies using event selectors, payload definitions and catalog versions. Never infer meaning from the integer alone.

### Resolving a mapping

- Start with the game's versioned catalog. Adopt shared defaults explicitly when authoring it. Generate runtime and offline mappings from the same source where available. See the [catalog guide](https://github.com/psygames-lab/psygodot/blob/main/analysis/EVENT_CATALOG.md).
- Apply explicit study overrides to a copy. Validate the final mapping before capture. For new games use integer codes 1–255, exclude 241–243, reject duplicate assignments and ambiguous selectors, and explain conflicts. Never renumber an existing study silently.
- Pin the effective catalog ID and version in session metadata. Preserve customized mappings alongside the session, including the corresponding offline mapping where supplied. Keep credentials out. A new default must never reinterpret an old session.
- Give each observation one owner. If the SDK handles a shared event, remove the game's duplicate emission in the same migration. A test receipt, a simulated marker and a physically observed signal are different evidence.

## New game checklist

Copy this table into the game README and fill in the right column before review.

| Decision | Document for this game |
|---|---|
| Entry and controls | Main menu path, normal Play action, visible recording indicator, cancel and stop controls |
| Boundaries | Session start and end, first measured action, rounds, pause behavior, blocks and retry |
| Data | Catalog ID and version, adopted shared events, game-specific triggers, study overrides and sampling choices |
| Devices | Supported outputs, Mock test sequence, real-device checks, failure and recovery behavior |
| Review | Save or export location, evidence of completion, supported replay modes and known limitations |

Run these checks before release. Record results for the game build and SDK version tested.

| Scenario | Expected evidence |
|---|---|
| Fresh launch and ordinary play | A complete game and retry without a lab dependency or research files |
| Behavior only | Done creates no session. Play, pause, resume and stop produce one valid session. Check both block policies if offered. |
| Mock | With pulses and the example 10/11/12 mapping, one round, one pause and one resume produce `241 → 10 → 11 → 12 → 242` once each. Keep any test code outside that session. Use the game's declared sequence for other catalogs. |
| Overrides | Reject reserved codes, collisions and overlapping rules. Verify one valid remap in the saved catalog and receipts. |
| Failure and recovery | Cancel preparation, disconnect during capture and retry. Show truthful outcomes and prevent duplicate sessions. |
| Review | Reopen a recording. Confirm its original mapping, available actions and unchanged raw data. Verify the session with [PsySpec](README.md#check-a-session). |

## Integration and verification

- In PsyGodot, use `study_panel.tscn` with a game theme or bind a custom view to `study_tools.gd`. Extend `study_session.gd` to add game metadata and offline mappings. See the [Godot guide](https://github.com/psygames-lab/psygodot/blob/main/STUDY_TOOLS.md).
- In PsyWeb, use `StudyTools` with your own controls or `mountStudyTools`. See the [browser example](https://github.com/psygames-lab/psyweb/blob/main/example/study.html). Keep the access key in memory. Export recordings before leaving the page.
- Report `round_start`, `pause` and `resume` once, at their actual transitions. With pause splitting enabled, the controller applies block boundaries before each observation and closes the final block at stop. With splitting off it adds no blocks. Games with other boundaries can manage blocks explicitly through the underlying session.
- Run the SDK study tests with this repository next to each SDK to check the shared examples. The tag lists cover gameplay and block events only. The Mock sequence assumes pulses enabled and the unmodified common rules. Reject invalid codes even during behavior-only setup.
