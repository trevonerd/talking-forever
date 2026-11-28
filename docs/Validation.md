# Release validation · 0.4.3

The 40-test suite passed. The [Windows executable report](release-0.4.3-check.json) covers tray startup, the English/Italian dashboard, local transcription and translation, and the final word of an Italian recording.

# Release validation · 0.4.2

The Windows test suite covers 40 cases. The [packaged executable report](release-0.4.2-check.json) records the live English/Italian interface switch, tray startup, speech and translation fixtures, and recovery of the final word after early microphone release.

# Release validation · 0.3.2

A read-only capture from the installed Forever client showed a visually empty draft with one byte used, 254 bytes remaining and append permission disabled. The previous marker format identified that byte as whitespace. Regression coverage exercises one and several spaces and preserves native capacity accounting. A second test holds the first translation in the worker while a second utterance arrives, introduces a missing badge and an input check interrupted before dispatch, then verifies both insertions drain in order after their receipts. The speech worker and queue are real in that test; translation and the game window are simulated.

# Release validation · 0.3.0

32 automated tests passed. They cover a stale clipboard recovery item alongside three successive dictations, a new chat after sending, edits and selections, repeated text from separate recordings, capture of keyboard shortcuts and two automatic pause boundaries. An early-release test through the packaged microphone callback and recognizer preserved the final word (Italian for “castle”) when release preceded the last audible sample by 180 ms. Input audio was synthetic. No message was posted to a live WoW chat during this release check.

The speech comparison used the same four synthetic inputs for both releases. Version 0.2.0 used Balanced and the previous translation path. Version 0.3.0 used Quality and dedicated OPUS-MT TC Big. An Italian instruction to wait for the healer before opening the door yielded “Wait for the guard before opening the door” with 0.2.0 and “Wait for the healer before you open the door” with 0.3.0. For the reverse direction both systems translated that instruction correctly. These are examples from a small test set. Raw speech results are in release-0.3.0-check.json and comparison-0.3.0.json.

## Historical validation · 0.2.0

The automated suite covers draft identity, whisper recipient changes, combat, edit permissions, byte limits, command and control characters, checksum rejection, partial delivery and confirmation. A hidden Windows edit control received the complete accented test phrase through the shipping WM_CHAR routine. The focus and badge gates were stubbed for that isolated control test.

For a live acceptance check, open an empty native chat outside combat, wait for **Voice draft**, hold F8, speak and release. Check that the text and recipient are correct before pressing Enter. Repeat with a whisper, switch recipients during transcription, and check that the new box stays empty. Live Forever draft insertion was unavailable for verification on the installation machine.

## Historical validation · 0.1.0

## Verified on the installation machine

| Check | Result |
| --- | --- |
| Installed client | Wow.exe file version 1.60.1.71139, product wowf. The matching UI source at d9c22e3 and installed Forever addon metadata use interface 16001. |
| Addon deployment | Six source files copied directly into the requested TalkingForever directory and compared by SHA-256. Bindings.xml parses, all three Lua files compile under Lua 5.1, and every Lua entry in the TOC exists. |
| Regression suite | 19 tests passed. Covers both addon locales, native UI initialization with mocks, chat routing, refusal of unavailable destinations and combat preparation, focused whispers and draft preservation, keyboard modifiers, mouse and controller combinations, alt-tab, disconnection, cancellation of late inference, duplicate suppression, corrupt configuration and model handling, clipboard ownership and UTF-8 chunking. |
| Portable executable | Started its tray and settings window with the mic closed. All three settings tabs initialized. The verification run used its packaged libraries and model files. |
| Microphone | The default Windows input delivered a 480-sample mono 16 kHz callback without overflow. Samples from this hardware probe were discarded. The separate speech tests used synthetic fixtures. |
| Local dictation | English and Italian fixtures passed content and length checks. Automatic language selection also recognized the English fixture. Two voiced clips per fixture were segmented by WebRTC VAD. Synthetic silence and low-amplitude noise produced no draft. |
| Translation | Italian → English and English → Italian passed content and length checks. The EN→IT decoder appends the model's required source end token. Unnatural phrasing remains possible. |
| Other languages | A separate French eSpeak sample exercised the multilingual CPU path. It recognized several words but mistranscribed the door-location phrase. This is a smoke test, not an accuracy benchmark. |
| Gamepad and graphics | SDL and Vulkan initialized. The RTX 5080 ran inference. No physical controller was connected. Input transitions and chords were exercised with mocks. |
| Live WoW | The game was not running during verification. Live account login, actual chat posting, combat restrictions, native gamepad navigation and in-game FPS remain unverified. |

## Measured inference

One local run of the packaged x64 executable on an Intel Core Ultra 7 265K and NVIDIA GeForce RTX 5080. Balanced model, default four-thread cap, two short speech segments. Elapsed time below covers decoding both segments. Microphone capture, silence timeout, clipboard transfer and user confirmation are outside the measurement.

| Fixture and task | Audio | Elapsed | Process CPU time |
| --- | ---: | ---: | ---: |
| English, specified language, CPU | 4.36 s | 0.97 s | 3.80 s |
| Italian, specified language, CPU | 5.22 s | 0.96 s | 3.83 s |
| English, automatic language, CPU | 4.36 s | 1.86 s | 7.38 s |
| Italian → English, CPU | 5.22 s | 0.96 s | 3.89 s |
| English → Italian, CPU | 4.36 s | 1.03 s | 4.78 s |
| English, warmed Vulkan, repeated run | 4.36 s | 0.03 s | 0.02 s |

Peak process working set for the complete verification run was **482.7 MiB**, including GUI, translation, CPU and GPU initialization. CPU time sums all threads. The first Vulkan decode in an earlier run took **9.29 s** while the driver prepared shaders. Timing varies with drivers, model, CPU/GPU contention and clip length. Separate gaming FPS measurements have not been made.

The recognizer captured both sentences in the Italian fixture. In English, they mean “The group is ready! See you in front of the castle door.” The generated translation conveyed both ideas but included “We see us in front of the castle door.” Review is especially important for names and translations. The raw fixture results are in release-check.json.

## In-game checklist

Complete this section in the installed Forever client with the player's preferred input device. Use a consenting whisper recipient for any send test.

- [ ] Enable Talking Forever in the AddOns list. Log in, open /tf, and verify Settings → AddOns registration. Confirm that a UI reload restores the destination and minimap preference.
- [ ] Open a whisper, type a prefix, hold Talk and release. Copy the phrase, prepare the active box, paste at the end and inspect the header, recipient, existing prefix, accents and punctuation before sending.
- [ ] Dictate while moving with chat closed. Open the destination chooser and inspect Say, Yell, Guild, Officer, Party, Raid, Instance, a named channel, and a whisper. Party/Raid/Instance need suitable group membership. Verify that unavailable channels lead to a chooser.
- [ ] Switch away from an open whisper before a transcription completes. Verify the companion sends nothing. Reopen or select the intended recipient before paste. Test Last destination across a departed custom channel, logout and /reload.
- [ ] In combat, confirm addon preparation defers to the native chat box. Check for blocked actions and Lua errors while using the native box. Inspect the current edit box when using a chat replacement such as Prat or WIM.
- [ ] Hold and release a controller chord while moving. Try LB+RB on the intended physical device. Test Copy, Mute, native confirm/cancel, disconnect during speech, and reconnect. Test each target controller and any ConsolePort/Steam Input profile separately.
- [ ] Test keyboard-free use end to end, including the separately mapped one-action Paste. Verify the profile produces one paste and requires a separate native send.
- [ ] Start Always On, speak two phrases separated by a pause, and check their order. Try silence, a noisy room and nearby speech. Test click to finish, drag, lock, hide, reset, Shift + right-click to copy, and middle-click to cancel a phrase. Change UI scale and confirm the native button stays on screen.
- [ ] Right-click the floating microphone with a draft open and choose an automatic destination. Confirm the existing draft keeps its destination and the minimap menu and addon settings reflect the selection. Close the draft and open a new one with the microphone. Check the new destination before entering any text.
- [ ] Unplug the microphone while recording. Select the recovered input. Alt-tab during recording and during decoding. Confirm the stream stops and stale text never appears. Relaunch the companion to verify listening starts off.
- [ ] Test long Unicode messages, near-full native chat drafts, restricted channel permissions and repeated speech. Verify each chunk fits before sending. The companion cannot measure the remaining space in an already populated game edit box.
- [ ] Compare frame times in the same scene and graphics configuration with the companion closed, idle, listening and transcribing. Repeat on CPU and Vulkan, especially on a GPU-limited system. Record build, hardware and profile alongside the results.
