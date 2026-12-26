# Building and maintaining Talking Forever

## Modules

- **TalkingForever/** is the entire deployable addon. The TOC loads localization, destination handling and native UI in order. WoW loads Bindings.xml by convention. ChatFrameUtil and the native edit box own the final draft, channel header and Send action.
- **companion/platform_win.py** queries foreground identity, polls configured keys and owns clipboard writes. **gamepads.py** reads mapped and generic controllers through SDL2. **delivery.py** checks the addon's visible badge and uses native paste and verifies each draft receipt in the foreground game window. The optional automatic modes request Enter through Windows after a matching paste receipt. A local send event cannot prove server delivery.
- **session.py** owns capture, a bounded PCM queue and the recording lifecycle. **speech.py** detects voiced frames, loads checked model files, recognizes samples, optionally translates and prepares literal text. A single worker serializes inference and model changes.
- **app.py** runs the GUI event loop, tray and input transitions. The floating microphone and its menu live in `Interface.lua`. `VoiceDraft.lua` publishes clicks in the visible badge, and `delivery.py` checks its sequence and checksum before the companion handles them. **options.py** presents controls and learns chords. **settings.py** validates and atomically saves preferences. **verify.py** exercises the frozen binary with explicit WAV fixtures.
- Cancelling a whole session increments its number. Cancelling one phrase leaves earlier jobs intact. The worker checks that number during decoding, and the UI drops late completions. The active microphone closes before a completed phrase enters processing. In Always On, the capture stream stays open through normal phrase boundaries.
- Desktop model files live under models next to the executable or in the user's local cache. A SHA-256 check precedes loading. Downloads use a temporary file and replace the cache entry only after its length and checksum match. No inference endpoint or network listener is needed.

## Build and test on Windows x64

Use CPython 3.12 with Tcl/Tk. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\.venv\Scripts\python -m unittest discover -s tests
.\.venv\Scripts\python build.py .\build .\dist
.\.venv\Scripts\python package.py --addon-only .\release
powershell -NoProfile -ExecutionPolicy Bypass -File tests\fixtures.ps1 .\build\fixtures
Start-Process -FilePath .\dist\TalkingForever\TalkingForever.exe -ArgumentList '--verify .\build\fixtures .\build\verification.json' -Wait
Get-Content .\build\verification.json
```

Use a dedicated build and dist directory. PyInstaller refreshes its TalkingForever output folder. A default build has no model weights. For offline development, pass `--bundle-models` or a previously verified models folder as the third positional argument. The fixture generator requires installed Microsoft English and Italian desktop voices. The verifier reads those WAVs, writes a JSON report and never opens a microphone.

For a combined release with matching addon and companion versions, run `python package.py .\dist\TalkingForever .\release`. Use the addon-only command when packaging just the Lua addon.

Use `.\install-addon.ps1 -Test` to install **Talking Forever Test** beside the CurseForge copy. Restart WoW, enable the test addon and disable the CurseForge copy in the AddOns list for the character you want to test. Test copies use TFT P, TFT C and /tft. Use the matching companion build and open **Options → AddOns → Talking Forever Test → Gamepad**.

The verifier fetches any missing speech and Italian ↔ English models. It exercises the optional multilingual model when its files are already present in `verify-cache/m2m100-1.2b` next to the report. To test a clean first launch, use a fresh local app-data folder.

Copy the complete portable folder to distribute it. Preserve the licenses and model cards. For distribution of the addon alone, archive the TalkingForever folder as the ZIP's one top-level directory, with TalkingForever.toc immediately below it. Use README.md as installation guidance and disclose the external Windows companion on the distribution page.

To build the Windows setup, use [Inno Setup 7](https://jrsoftware.org/inno-setup/downloads) and pass its command-line compiler and the verified portable folder:

```powershell
.\.venv\Scripts\python installer\build.py 'C:\Tools\Inno Setup 7\ISCC.exe' .\dist\TalkingForever .\release
```

Setup contains the same companion runtime as the portable ZIP. Both release formats exclude model weights. Setup offers the pinned Balanced model as a 60 MB download and verifies its SHA-256. The companion fetches any other models when selected and caches them under `%LOCALAPPDATA%\TalkingForever\models`. The setup and portable executable are unsigned.

The updater reads the repository's latest stable GitHub release. For each release, upload `TalkingForever-<version>-setup-windows-x64.exe` before marking it latest. The updater requires an exact asset URL, size and SHA-256 from the GitHub release API, and rechecks the file before opening it through Windows.

## Release roadmap

The first build includes core dictation, clipboard recovery, the native channel chooser, local translation and automated regression coverage. The remaining release gate is the live checklist in Validation.md. Collect results on physical Xbox, DualSense, DualShock and Switch Pro devices, including concurrent use with WoW and optional controller addons. Measure in-game frame times in comparable sessions. After live validation, compare CPU and Vulkan frame-time impact while gaming and evaluate Steam Deck/Linux foreground, tray and clipboard backends. Additional translation pairs require a pinned model, suitable license, tokenizer and bilingual fixture tests.
