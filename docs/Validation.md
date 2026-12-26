# Alpha verification · 1.0.11-alpha.1

Run the full Windows suite with Inno Setup 7 on PATH. The release workflow checks all three archives or executables and their uploaded digests. The following in-game checks remain manual.

- Use a private test conversation. Confirm Italian to English translation and both independent send modes. Test two phrases in succession and a draft with pre-existing text. No automatic Enter should occur on the pre-existing text.
- Test native and WIM whispers. Switch recipients during transcription. Cancel with F7 at a pause, then verify the next message. Check the tray after covering the marker or microphone and switching apps.
- Test TF P and TF C, overlapping SDL shortcuts, controller disconnect while held, keyboard mode during the picker, B to cancel and X to keep a whisper for this session. Confirm the recipient is absent from SavedVariables after logout.
- Try settings, setup, shortcuts and the minimap in combat. Repeat with other UI addons enabled one at a time. Record the client build and the function named in any ADDON_ACTION_BLOCKED or ADDON_ACTION_FORBIDDEN event. Keep chat text and identities out of reports.
- Try window movement, UI scaling and HDR. Verify that the tiny upper-left marker stays visible and that capture recovers after moving the microphone.
- Check both installer languages and rollback to the stable version.

All results below refer to earlier versions. Current defaults are F6 for hold, F7 for cancel and F8 for continuous listening.

## Release validation · 1.0.2

The update tests cover numeric version comparison, reuse of a verified download, rejection of invalid origins and checksums, cleanup of partial files, and a second checksum check before opening setup. The [packaged companion report](release-1.0.2-check.json) verifies the manual check in Advanced settings and that opening setup requires an explicit click.

## Release validation · 1.0.1

The 54-test regression suite covers hiding the floating microphone and its status signal while the world map is open, restoring it afterward, and retaining the user's visibility preference. The WIM checks use the interface of WIM 3.19.10 and simulate character whisper focus, sending, reopening the same recipient, and switching recipients. The [executable report](release-1.0.1-check.json) covers 12 Tauren fixtures with Balanced and Quality, including a single-word recording, automatic language detection, and both Italian ↔ English translation directions.

## Release validation · 1.0.0

Verified on Windows x64 with WoW Forever client `1.60.1.71139` installed on November 28, 2026. The matching addon and companion are both version 1.0.0.

The November 30 distribution refresh removes model weights from setup and the portable ZIP. The [executable report](release-1.0.0-check.json) records a run of the refreshed build. With no speech model on disk in its test profile, the companion downloaded and verified the 59,707,625-byte Balanced model before running the microphone check. The Italian-to-English model was available in the test cache.

| Check | Result |
| --- | --- |
| Regression suite | 52 automated tests passed. Coverage includes Lua 5.1 addon behavior, the Windows clipboard, and multilingual speech and translation. Dictation tests cover opening only after processing, separate verified sends in continuous mode, appending to the same manual draft, rejection of another recipient, and overlapping speech processing. |
| Companion setup | Lua and Windows fixtures verify the English welcome in both game locales, delayed reminders, hidden microphones before detection, saved visibility preferences, and the separate confirmation shortcut. The fixture checks that a held modifier blocks the shortcut and a confirmation can never trigger the chat-opening shortcut. |
| Packaged companion | The [executable report](release-1.0.0-check.json) verifies tray startup, the visible version in English and Italian, and a synthetic microphone test that displays the Italian transcript and English translation without creating a game draft. It verifies that ending the test restores the original window height. It also covers CPU transcription and translation, Auto backend with Vulkan available, and retention of the final word on early release. |
| Precision recognition | The pinned cached speech and translation weights produced the expected terms in Italian transcription, Italian → English, and English → Italian with synthetic audio. |
| Built-in WoW glossary | With synthetic English and Italian audio, Balanced and Quality recognized “Orgrimmar” both alone and in a sentence. The same Balanced Italian single-word fixture had produced “Ogni mare” without the glossary. Ordinary control phrases kept their meaning. |
| Multilingual translation | Synthetic Italian and English audio exercised Spanish, French with automatic source detection, and German. In a text comparison, M2M100 1.2B preserved a Spanish instruction to wait at an entrance and the future meaning of a Chinese meeting instruction where the 418M model did not. The larger model still changed the nuance of Italian “Non attaccate ancora” into Spanish “No ataques más”. Review before sending. |
| Physical input | The default Windows microphone delivered a 480-sample mono 16 kHz block without overflow. The probe discarded the samples. |
| Addon install | All nine installed addon files matched the source by SHA-256. The floating microphone and minimap icon appeared in the live Forever client in the preceding development build. |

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

Use a private test context for automatic sending.

- [ ] Log in with the companion closed. Verify that the download popup waits until gameplay is idle, the minimap button opens the addon settings, and the floating microphone stays hidden. Copy the download link and reopen the popup from the addon settings or with `/tf setup`. Leave the link field unfocused, launch the matching companion, and verify that the popup closes and the version message and floating microphone appear.
- [ ] Hold the Talk shortcut with chat closed, speak and release. Verify that chat opens after processing. Repeat with single-recording automatic sending enabled in a private test context.
- [ ] With continuous automatic sending off, speak two phrases from a closed chat. Verify both appear in one native draft. Press Enter to send the draft.
- [ ] With continuous automatic sending on, speak two phrases with a pause. Choose the destination once if prompted. Verify that both become separate messages in that destination while the microphone stays active.
- [ ] Change or close a draft while the companion is processing. Check that the outcome stays in the intended chat. Repeat on focus loss, in combat, and with a message that exceeds the remaining space.
- [ ] Try a configured controller binding and unplug the microphone while recording. Confirm capture stops on loss of the device.
