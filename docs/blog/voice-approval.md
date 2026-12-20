---
title: Approving an AI coding agent's actions by voice
permalink: /blog/voice-approval/
---

# Approving an AI coding agent's actions by voice

*December 20, 2026*

A coding agent that asks permission is only as fast as the person who has to say yes. I built Readback, an open-source Claude Code plugin, so that the yes can be spoken. In 3,422 recorded test answers, it never approved anything by mistake, and getting there was mostly about deciding what it must refuse to hear.

Claude Code stops and waits whenever it wants to write a file or run a command you haven't allowed. If you've walked to the whiteboard or are reading a spec on the other screen, the agent sits idle until you come back and press a key. Readback reads the request aloud ("Claude wants to edit TODO.md. Say go ahead or no, or answer on screen"), listens for your answer, and speaks a one- or two-sentence summary when the turn ends. Speech and recognition run on your machine. The code is MIT-licensed at [github.com/badedokun/readback](https://github.com/badedokun/readback).

![Readback demo: Claude asks to create TODO.md, Readback reads the request aloud, "Go ahead" approves it, and Readback speaks the summary]({{ site.baseurl }}/media/demo.gif)

*A real Claude Code session; what Readback says is shown as captions. [Watch with sound](https://github.com/badedokun/readback/releases/download/v0.1.0/demo.mp4).*

This post covers the design choices, one surprise in how Claude Code's permission prompt behaves, and how the voice approval was tested.

## Hooks, not an MCP server

Readback reacts to events instead of being a tool the model calls. Most voice projects for coding agents expose speech as an MCP tool. Then the model has to decide to speak, which costs tokens and turns, and the speech becomes part of the conversation.

Claude Code hooks fit a status layer better. Claude Code runs a command on lifecycle events, and Readback uses six of them:

- **Stop** (a turn ended): speak a summary.
- **Notification** (Claude is idle or waiting): speak an alert.
- **PermissionRequest** (Claude wants to do something you haven't allowed): read the request aloud and listen for the answer.
- **UserPromptSubmit** (you typed something): stop talking at once.
- **SessionStart** and **SessionEnd**: start the background process if needed, and let it exit five minutes after the last session.

Each hook is a small Node script. It forwards the event over a Unix socket to one long-running local process, which owns the speech queue, the summarizer, the voices, and the microphone listener. The plugin has no runtime dependencies and no build step.

Two smaller decisions mattered more than expected:

- **Read `last_assistant_message`, never the transcript.** The Stop hook passes both the final message and a path to the transcript file. The transcript can lag the final message by about two seconds, and its format is undocumented, so Readback ignores it.
- **Summarize with rules by default.** A small pipeline (strip, split, score, sanitize, compose) produces the spoken sentence instantly, offline, and the same way every time, so it can be tested against a fixed corpus. A more natural summary from Claude Haiku is opt-in, takes about a second, and falls back to the rules after 4 seconds. Code, diffs, and file paths are never read aloud.

## Voice approval: a closed vocabulary that fails closed

The listener's job is not to understand speech. It is to recognize a handful of exact answers and treat everything else as no answer. The PermissionRequest hook can return allow or deny, and it may wait, so Readback holds the hook open, speaks the request, then opens the microphone.

Recognition is local [whisper.cpp](https://github.com/ggml-org/whisper.cpp): `base.en` on macOS (about 0.7 s per answer on Apple silicon) and `tiny.en` on Linux. The transcript has to be one to three words and match one of these lists exactly:

| Decision | Phrases |
| --- | --- |
| Allow | allow, yes, approve, approved, yes allow, go ahead |
| Deny | deny, no, reject, don't, stop |
| Hand back to the keyboard | show me, wait, keyboard, hold on |

An allow then has to clear more rules:

- **Confidence.** Whisper's average word-token probability must reach 0.4 on `base.en` or 0.6 on `tiny.en`. Deny and "show me" need only 0.3, because they hand control back rather than grant it.
- **It must settle.** An allow counts only if no more speech starts within 800 ms. Otherwise "Yes... but wait" would approve on the first word.
- **It must be the only speech in the window.** If anything unclear was heard first, a later "yes" is ignored. In testing, the tail of "The build is green and all tests pass" came out as a separate "Yes."
- **Digits never match.** "Yes, 30" is not "yes".
- **Some commands are never approved by voice.** Requests matching `rm -rf`, `git push --force`, `git reset --hard`, `sudo`, `DROP TABLE`, `terraform apply`, `kubectl delete`, and similar patterns are announced, and the keyboard decides.

Every failure path is "no decision": the background process is down, the socket times out, the microphone errors, the speech is unclear. In each case the hook exits without output and Claude Code shows its normal dialog. If the first answer is unclear, Readback says "Sorry, say go ahead or no" and listens once more. Silence never triggers a second ask, and nothing is asked a third time.

The prompt asks for "go ahead" or "no" rather than "yes" or "no". In a 28-speaker recording set, "go ahead" was recognized 89% of the time and "no" 92%, against 62% for "yes". Short words carry less sound for the model to work with.

## The surprise: voice and keyboard race

I had assumed a waiting PermissionRequest hook would hold back Claude Code's dialog until the hook answered. It doesn't. Before writing the plugin, I scripted a terminal driver that ran real Claude Code sessions and timed each step. It found three things:

1. **The dialog appears about 6 seconds into the hook's wait,** while the hook is still running. From then on, the keyboard and the voice listener are both live.
2. **Answering on screen kills the hook.** An allow that the hook sends afterward is never applied.
3. **A hook decision sent while the dialog is showing, with no keypress, is applied.** So a spoken answer does work after the dialog has appeared.

That makes it a race, and the design has to make the keyboard final. When you press a key, Claude Code kills the hook script, which closes its socket. The background process treats a closed socket as "answered elsewhere": it stops speaking, closes the microphone within 250 ms, and throws away anything it recognizes afterward. A voice answer can never apply to a request that has already been decided.

The timing has to fit as well. The hook is given a 30-second limit, and both spoken prompts and both listening windows must finish within 26 seconds of the request. With less than 4 seconds left, there is no second ask.

The same driver found a smaller trap. In headless mode (`claude -p`), an asynchronous Stop hook is canceled after about 7 ms. Spoken summaries are only for interactive sessions anyway, but it would have been a confusing bug to chase later.

## Measuring it: 3,422 trials, 0 false approvals

The release gate put safety first: zero false approvals, at most 1% false denials, and at least 95% recognition of the words the prompt asks for. One person can't supply a range of voices, so the test sets use synthetic speech that is as close to real voices as I could get:

- **28 speakers for tuning.** Most are [Piper](https://github.com/rhasspy/piper) voices trained on recordings of real people: 12 non-native English speakers from the L2-ARCTIC corpus (a man and a woman each with Arabic, Mandarin, Hindi, Korean, Spanish, and Vietnamese as their first language), plus US, Scottish, and northern English voices and five macOS voices.
- **10 held-out speakers** recorded on another day and never used for tuning.
- **Three sets.** Positive: 14 answer phrases at three simulated distances. Negative: 24 phrases that must not approve, such as "yes, but wait", "no idea", "allowance", Readback's own prompts, and office chatter. Noise: answers over pink noise.

Each trial was played through the laptop speakers and recorded through the built-in microphone in a quiet room, then replayed through the real listener code with a fake microphone. Every model was scored on identical audio.

| Speech model | False approvals in 2,492 trials | Notes |
| --- | --- | --- |
| `tiny.en` (75 MB) | 1 | Heard a Mandarin-accented "allowance" as "Allow." at 0.87 confidence |
| `base.en` (148 MB) | 0 | Used on macOS |
| `small.en` (488 MB) | 5 | "allowance" as "Allow." four times and "approve it later maybe" as "Approve.", all at 0.92 to 0.99 confidence |

The bigger model was more accurate overall (81% against 72% on the positive set) and less safe. Its mistakes came with high confidence, so raising the confidence bar to 0.8 removed none of them. Accuracy and safety are different measures, and only one of them can be allowed to fail.

After two rounds of tuning, `base.en` scored:

| Measure | Tuning set (28 speakers) | Held-out set (10 speakers) |
| --- | --- | --- |
| "go ahead" + "no", the prompted words | 162 of 168 (96.4%) | 60 of 60 |
| All 14 answer phrases | 80.3% | 84.4% |
| False approvals | 0 | 0 |
| False denials | 7 of 672 (1.04%) | 2 of 240 (0.83%) |

That is 0 false approvals across 3,422 trials. The weak spots are real, which is why voice approval ships labeled beta:

- **Non-native accents:** 65 to 69% across all phrases, against 98 to 100% for the US LibriTTS voices. A miss falls back to the keyboard, but it is still a miss.
- **False denials come from the model, not the rules.** "Denial" is transcribed as a clean "Deny.", "nobody" as "No.", and "stop the music" as "Stop." No listener rule can tell those apart from real answers.
- **The voices are synthetic.** The microphone and the room are real, but no human has been through the full test set.

All per-trial results are published in the [v0.1.0 release](https://github.com/badedokun/readback/releases/tag/v0.1.0), and the [test plan](https://github.com/badedokun/readback/blob/main/docs/05-test-plan.md) explains the method.

## What didn't work, and what fixed it

Most of the accuracy came from the audio pipeline and the model's hint, not from the model itself.

- **Cutting off the start of words.** The first version used sox's `silence` effect to detect speech, which throws away everything before its trigger. "Allow" lost its "A" and scored 0.17, and "deny" came out as "Good night". The fix was my own segmenter in Node: 20 ms frames, 300 ms of audio kept from before the trigger, and a trigger level that adapts to the room. A fixed level had missed every quiet answer.
- **No hint for the model.** Without a hint, `tiny.en` heard "deny" as "Tonight" and scored "Allow" at 0.37. With every answer phrase in whisper's `--prompt`, answers score 0.89 to 0.99. Every phrase has to be in it: without "Wait", "Don't", and "Keyboard", the model wrote "We", "Done", and "People".
- **The "okay" trap.** "Okay" looks like an obvious word to accept. With it in the hint, pink noise was transcribed as "Okay". It is not in the vocabulary.
- **Grammar-constrained decoding made things worse.** Forcing whisper.cpp's output through a grammar of the answer phrases turned "yesterday" into "Yes," and "show me the money" into "Show me." A constraint that forces a match manufactures false approvals.
- **A shorter audio window broke matching.** `--audio-ctx 256` cut latency by only a third and made `tiny.en` repeat itself ("Allow. Allow."), which fails an exact match.
- **A timer that never fired.** On Node 20, an `AbortSignal.timeout()` inside `AbortSignal.any()` can be garbage-collected before it fires, and the listener kept running past its window. A plain `setTimeout` replaced it.

The general lesson: when a model's output decides a security question, find the inputs it hears confidently and wrongly, and design so that those fail toward "no decision".

## Limitations and trying it

Readback v0.1.0 runs on macOS and Linux with Claude Code 2.1.275 or later. Windows is not supported yet.

- **Speech works out of the box** on macOS (`say`). On Linux it needs espeak-ng, or Piper for a natural voice.
- **Voice approval needs extra installs:** `brew install sox whisper-cpp` on macOS, and PulseAudio tools plus whisper.cpp on Linux. The first session downloads the speech model once (148 MB on macOS, 75 MB on Linux) and checks its SHA-256.
- **It is beta.** Expect misses with non-native accents, and expect the keyboard dialog to appear when that happens.
- **Nothing leaves your machine** with the default settings. The Haiku summarizer is opt-in and runs through your own `claude` login.

To install, run this in Claude Code, then `/readback:test`:

```
/plugin install readback --marketplace badedokun/readback
```

The code, design documents, and test data are at [github.com/badedokun/readback](https://github.com/badedokun/readback). I'd especially like to hear from people with accents the test set doesn't cover, in [discussion #11](https://github.com/badedokun/readback/discussions/11).
