# Changelog

All notable changes to Readback. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- The voice-approval speech model now downloads from this repository's GitHub release `models-v1`, with Hugging Face as a fallback. The files are byte-identical and the SHA-256 is still checked. GitHub's download count is the only usage signal we have; nothing else is sent.
- `/readback:test` and the README invite users to say hi in discussion #11.
- The README notes that sessions already open at install need a restart.

## [0.1.0] - 2026-11-30

First public release.

### Added
- **Spoken turn summaries.** A one- or two-sentence summary when Claude finishes, in `brief` or `chatty` mode. It never reads code, diffs or paths aloud. An optional Claude Haiku summarizer is available (`summarizer = "claude-haiku"`, off by default).
- **Attention alerts** when Claude is idle or needs permission.
- **Voice approval (beta)** of permission prompts. Say "go ahead" or "no" ("yes", "allow", "deny", "show me" and others work too); the keyboard always wins. If an answer is unclear, Readback asks once more. Destructive commands are never approved by voice.
- **Commands:** `/readback:stop`, `mute`, `unmute`, `mode`, `voice`, `rate`, `repeat`, `status`, `test`.
- **Engines:** macOS `say`; Piper and espeak-ng on Linux.
- **Speech model:** Whisper `base.en` on macOS, `tiny.en` on Linux, downloaded once from a pinned URL with a SHA-256 check.
- **Privacy:** with the default settings nothing about your sessions leaves your machine.
- **"Answer on screen."** after a spoken summary that ends with Claude's question: voice answers are for permission prompts only.

### Known limitations
- Voice approval is **beta**. In 3,422 recorded test answers (38 voices, 16 with non-native accents, 3 distances) it never approved by mistake. It heard 96.4% of "go ahead" and "no", the words it asks for, and all 60 from 10 voices it was not tuned on. Across all 14 accepted phrases it heard 80–84%, and non-native accents are the weak spot (65–69%). Every miss falls back to the keyboard. Two release gates are not met: accuracy on all 14 phrases, and false denies on the tuning voices (7 of 672, where the gate allows 6; mostly "denial" heard as "Deny") ([test plan §4](docs/05-test-plan.md)).
- With other people talking nearby, voice "yes" often won't go through and you answer on screen: an allow must be the only speech in its window.
- Windows and WSL are not supported yet.

### Dogfood
- Used in daily Claude Code work by the maintainer before release: "working and behaving correctly; developers may find it very useful." It found three bugs, fixed in this release: `/readback mute` (a space instead of a colon) went to Claude instead of Readback; a session open before installing never downloaded the speech model; and a spoken question from Claude invited a spoken answer that nothing listened for.

### Release checks
- CI: unit tests on macOS and Ubuntu (Node 20 and 22), the no-network test, and the Linux audio job (Piper, espeak-ng and the listener loop).
- Live macOS acceptance run (`spike/run_m1_live.py`): 7/7 with Claude Code 2.1.332.
- Security checklist ([04 §7](docs/04-security-privacy.md)): broker failure paths pass; 0 false allows in the negative audio set; `never_by_voice` defaults unchanged since M1; no network calls in the default configuration other than the pinned model download; model SHA-256 pins verified.

[0.1.0]: https://github.com/badedokun/readback/releases/tag/v0.1.0
