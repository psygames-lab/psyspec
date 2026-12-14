# Framework review notes

14 December 2026 · File format `0.2.0` · Protocol `0.1`

Six independent agent reviews examined the local implementation. Completeness covers data integrity, fault reporting and module boundaries. Usability covers setup through export and verification. Scores are reviewer judgments on a 0–10 scale. Round two averages four module scores equally. Other rounds use the overall scores.

| Round | Completeness | Usability | Findings and changes |
|---|---:|---:|---|
| 1 | 7.0 | 7.0 | The first LSL marker could precede subscription. Audit failures could leave devices busy. Bridge now waits for a receiver and releases devices on failure. Both SDKs check rules before startup. |
| 2 | 8.13 | 8.0 | OBS polling could overlap shutdown. Checks could accept interrupted runs or incorrect codes. Shutdown now waits for polling. Verification checks termination, rules and write results. |
| 3 | 9.1 | 8.6 | Starting a session removed previous download links. Nested selectors differed between SDKs. Downloads now persist for the page lifetime, matching uses object keys and guides cover pairing and verification. |
| 4 | 9.0 | 8.8 | Web sampling could stop silently. Paused or empty recordings and reordered markers could pass. Sampling now counts errors and continues. Pauses interrupt a session. Archiving and verification check file size, and the verifier compares request order. |
| 5 | 9.1 | 9.0 | Late callbacks could send markers after the closing anchor. Missing samples could appear valid. Both clients reject late events, count missing samples and the verifier checks anchor sources. |
| 6 | 9.5 | 9.5 | Final review scores reflect locked device options during capture and clearer interruption messages. After review, the verifier was updated to distinguish repeated clock records from two requests on one browser clock tick. |

## Evidence

- [Cross-engine runs](README.md#verify-both-sdks) with `mock`, `loop` and `lsl` each produced 18 events in Godot 4.6.2 and Chrome. Order and non-time fields matched. Both SDKs rejected an extra hit 50 ms into shutdown. An independent LSL receiver observed `241, 17, 17, 243, 242` twice, once per client.
- Godot calibration produced five checks between the two anchors. Chrome exported consecutive behavioral and mock sessions and retained the earlier downloads.
- A Chrome session recorded an isolated blank OBS scene. The archived video decoded to 289 frames. Pausing another recording produced `obs_paused`, preserved 260 frames and failed verification.
- All 15 immediately closed browser sessions passed. Three shared a browser timestamp across two distinct clock observations. Duplicating a full observation failed verification.
- Other cases included disk errors, disconnects, pairing failures, sampling errors, missing pulses, incorrect codes, missing replies, reordered requests and empty videos. Some cases used edited temporary copies. Test instructions are in [PsyBridge](https://github.com/psygames-lab/psybridge), [PsyWeb](https://github.com/psygames-lab/psyweb) and [PsyGodot](https://github.com/psygames-lab/psygodot).

Software loopback cannot demonstrate physical serial or EEG receipt. Verify the target hardware, TTL behavior, recorded content, physical stimulus onset, latency and jitter in the lab. Game migration and downstream analysis were outside the review.
