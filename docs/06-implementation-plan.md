# Readback — Implementation Plan

| | |
|---|---|
| Version | 1.0 |
| Date | 2026-11-24 |
| Start date | Not scheduled. The build is deferred by decision on 2026-11-24. |

Milestones run in order. Each has a gate that must pass before the next one starts. Effort assumes one developer working with Claude Code.

## M0 — Spike (≈ 1 day)

Goal: prove the hook facts this design depends on.

- [x] Write a capture plugin that logs the stdin of every hook event to a file. Record fixtures for Stop, Notification, PermissionRequest, UserPromptSubmit and SessionStart/End.
- [x] Confirm that Stop carries `last_assistant_message` and that it matches the visible final reply in 20 turns.
- [x] Confirm the PermissionRequest output schema: return allow, then deny, then nothing, and observe the dialog behaviour.
- [x] Confirm that typing `/readback:stop` reaches UserPromptSubmit and that `decision:block` + `suppressOriginalPrompt` keeps it from Claude. If not, test `UserPromptExpansion`.
- [x] Confirm a sync PermissionRequest hook can wait 20 s without side effects.
- [x] Speak `last_assistant_message`'s last sentence with `say` from an async Stop hook.

**Gate:** all six confirmed, or the design docs updated with the workarounds. **Passed 2026-11-24.** See [spike/README.md](../spike/README.md).

## M1 — macOS alpha (≈ 1 week)

- [x] Shim and daemon skeleton: IPC, lock file, lifecycle (SessionStart/End).
- [x] Rules summarizer and sanitizer, plus 30 golden cases.
- [x] Speech queue (priority, dedupe, newest wins, barge-in) and the `say` engine.
- [x] Notification alerts.
- [x] Commands: stop, mute, unmute, mode, repeat, test, status.
- [x] Permission broker: describe, gate, and announce-only mode.
- [x] Answer listener: sox + whisper.cpp `tiny.en`, the vocabulary matcher, and confidence handling.
- [x] Contract tests on the M0 fixtures.

**Status 2026-11-24:** all M1 tasks done. Unit, golden, contract and end-to-end tests pass (75), and the live run (`spike/run_m1_live.py`, real Claude Code, speakers and mic) passes 6/6. The gate below is still open.

**Gate:** the author uses it daily for 5 working days. There are zero false allows in daily use, and every observed speech miss has been added to the golden corpus.

## M2 — Public v0.1 (≈ 1–2 weeks)

- [x] Linux support: Piper and espeak-ng engines; PulseAudio/PipeWire capture (`parec`, `pw-record`). Engine smoke and the listener loop pass in a Linux container with a PulseAudio null sink.
- [x] Optional Haiku summarizer (`summarizer = "claude-haiku"`): p50 1.1 s, falls back to rules on timeout or error.
- [x] Config file and project override, enforcing the safety restrictions (built in M1; M2 adds validation of `engine` and `summarizer`).
- [x] Golden corpus at 100 or more cases (102). Writing the new cases, and the Haiku work, found and fixed 16 speech-rule problems (none changed an existing case).
- [x] Audio sets recorded: 28 speakers (12 non-native), 3 distances, 2,492 trials, scored with tiny.en, base.en and small.en (05 §4).
- [ ] Audio release gates passing: 0 false allows holds with base.en, also with the re-ask. Accuracy on all phrases (79% / 82%) and false denies (1.8%) do not yet; on the prompted "go ahead" / "no", 94.6%. small.en is more accurate (81% / 85%) but approved 5 times by mistake, so it is not used.
- [x] CI: macOS and Linux matrix, a no-network test, a nightly contract job (`.github/workflows/`). Each job was run locally (Docker for Linux, `--network none` for no-network); the workflows first run on GitHub with the M2 pull request.
- [x] README with a 25-second demo video (recorded from a real session by `spike/demo/`), install steps, safety notes and the tested Claude Code version.
- [x] `marketplace.json`; release v0.1.0 (2026-11-30).
- [ ] Listing in Anthropic's plugin directory (submitted from the developer portal; the repo passes `claude plugin validate --strict`).

**Gate:** all exit criteria in [05-test-plan.md](05-test-plan.md) §6 are met.

## M3 — v0.2

- [ ] Windows and WSL engines (PowerShell `System.Speech`).
- [ ] Kokoro engine, plus cloud engines (OpenAI, ElevenLabs) behind opt-in.
- [ ] Global stop hotkey (FR-37).
- [ ] Contributor guide for adding engines; issue templates for "speech-rule miss" and "new engine".

## Definition of done (every task)

- Unit and contract tests are added or updated, and CI is green on macOS and Linux.
- No message text appears in logs at the default level.
- The docs (requirements trace, design) are updated if behaviour changed.
