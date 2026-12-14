# State and input replay

The optional `draft-1` replay profile uses the existing 0.2.0 manifest and event stream. It requires no new connection to PsyBridge. Games may support any subset of these capabilities.

| Capability | Source | Result |
|---|---|---|
| State recording and replay | `frame/frame_sample` | A game captures JSON values and renders an observed state at a selected time. |
| Input recording and visualization | `input/input_raw` | A keyboard, pointer or controller overlay shows the most recent value of each control. |
| Input simulation replay | `input/input_step` and `metadata.replay` | An isolated game adapter advances from the initial conditions. Recorded states serve as comparison points. |

## Recording

Keep session-relative integer microseconds and file order. For normalized input, write `{device, control, value}` such as `{"device":"keyboard:0","control":"KeyD","value":1}`. For `input/input_reset`, specify a `device` to release just that device or an empty payload to release all devices. Use stable per-session device IDs, physical key codes where available, pointer buttons and coordinates, controller buttons and signed axes. Zero releases a button or centers an axis. An input reset (blur, focus loss, hidden page or device removal) clears held controls. Bound input capture to gameplay and exclude text entry, pairing and replay controls. Legacy native input payloads can be displayed when their meaning is known.

### Device layouts

The SDK overlays show the devices present in the entire recording. A reset clears highlights while keeping the same device positions. The layouts use these identifiers for normalized input.

| Device | Controls |
|---|---|
| `keyboard:0` | Physical codes such as `KeyQ`, `ArrowLeft`, `ShiftRight` and `Numpad7`. The compact 78-key overlay omits the number pad and the clusters above the arrows. Omitted keys remain distinct in recordings. |
| `pointer:0` | `button0` through `button4` for left, middle, right, back and forward. Use `x` and `y` for pointer position. |
| `gamepad:0` | Standard gamepad button indices 0–3 for south, east, west and north, 4–5 for bumpers, 6–7 for triggers, 8–9 for back and start, 10–11 for stick clicks, 12–15 for up, down, left and right, and 16 for guide. `axis0` through `axis3` hold left X/Y and right X/Y. |

Native Godot events retain engine numbering in the log. Both readers translate these on load. Older logs may lack the left/right modifier location. In that case the overlay uses the left key. Only recorded controls can light up.

### State and simulation

State-only recordings can use existing samplers at any interval. For verified simulation, declare `metadata.replay` with `version`, `state_schema`, `input_map`, fixed `step_usec`, `initial_state` and `seed`. Pin a compatible game build and save any external decisions needed by the game. Tick zero is optional and describes the initial state. For each logical update starting at tick 1, record one ordered `actions` array (including empty arrays) in `input_step` and the resulting state in `frame_sample` with the same integer `tick`. Use a fixed simulation step even if rendering slows down. Store scene transitions or teleports as a change of `segment` when using interpolation. A browser animation frame or a raw key event alone does not identify the update that consumed an action.

## Playback contract

- Use a single clock for the scene, inputs and event list. Play, pause, change speed, seek in microseconds and step between samples. At a time tie, select the last row in file order. Seeking backwards restores held inputs. Session end clears them.
- Show the last observed state at or before the cursor. Only explicitly selected continuous scalar fields may be linearly interpolated for display between adjacent samples. Keep all recorded values unchanged. Disable interpolation across pauses, resets, gaps and discontinuities.
- State playback calls the game's state renderer with a copy. Simulation uses a fresh reset and a game step callback with the ordered actions, fixed duration and tick. Never inject OS input or write a score, recording, event, marker or equipment command. Process every step regardless of playback rate. Cache the verified results for arbitrary seeks.
- Reject unsupported versions, incompatible adapters, incomplete steps and dropped data for simulation. Compare returned fields against recorded samples, report the first differing tick and retain state playback if verification fails. The adapter must establish build compatibility and provide deterministic game logic. Matching sampled fields does not prove equality of unrecorded variables.
- Existing recordings without this profile remain readable. Missing inputs or states are unavailable. Do not infer commands from a recorded trajectory.

## Shared acceptance example

Run `python check.py examples/replay` from PsySpec. The checker validates the metadata and tick pairs for sessions declaring `draft-1`. Each SDK runs the adapter and checks numeric values with absolute tolerance 0.00001. Other values and field sets must match exactly. The [synthetic recording](examples/replay/) uses a 10 ms update and an initial x of zero. The adapter adds the supplied `move_x` value once per tick. It consumes neither the displayed buttons nor a future state sample.

| Cursor (µs) | Input display | Recorded x |
|---:|---|---:|
| 3,000 | D down | 0 |
| 12,000 | D up, left stick 0.5 | 1 |
| 13,000 | Stick 0.5 and south button down | 1 |
| 15,000 | Stick 0.5 and south button up | 1 |
| 20,000 | Stick 0.5 | 1.5 |
| 23,000 | Blur clears controls | 1.5 |

At 15,000 µs optional interpolation gives x = 1.25. Replay must reach 1, 1.5 and 1.5 on ticks 1–3. Changing the second command to zero must flag tick 2. Cross-engine parity applies to this shared fixture. Real games need compatible adapters and data.
