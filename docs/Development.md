# Building and maintaining Talking Forever

## Modules

- **TalkingForever/** is the entire deployable addon. The TOC loads localization, destination handling and native UI in order. WoW loads Bindings.xml by convention. ChatFrameUtil and the native edit box own the final draft, channel header and Send action.
- **companion/platform_win.py** queries foreground identity, polls configured keys and owns clipboard writes. **gamepads.py** reads mapped and generic controllers through SDL2. **delivery.py** checks the addon's visible badge and uses native paste and verifies each draft receipt in the foreground game window. Draft submission stays in WoW.
- **session.py** owns capture, a bounded PCM queue and the recording lifecycle. **speech.py** detects voiced frames, loads checked model files, recognizes samples, optionally translates and prepares literal text. A single worker serializes inference and model changes.
- **app.py** runs the GUI event loop, tray and input transitions. The floating microphone and its menu live in `Interface.lua`. `VoiceDraft.lua` publishes clicks in the visible badge, and `delivery.py` checks its sequence and checksum before the companion handles them. **options.py** presents controls and learns chords. **settings.py** validates and atomically saves preferences. **verify.py** exercises the frozen binary with explicit WAV fixtures.
- Each cancellation increments the session number. The worker checks that number during decoding, and the UI drops late completions. The active microphone closes before a completed phrase enters processing. In Always On, the capture stream stays open through normal phrase boundaries.
- Desktop model files live under models next to the executable or in the user's local cache. A SHA-256 check precedes loading. Downloads use a temporary file and replace the cache entry only after its length and checksum match. No inference endpoint or network listener is needed.

## Build and test on Windows x64

Use CPython 3.12 with Tcl/Tk. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\.venv\Scripts\python -m unittest discover -s tests
.\.venv\Scripts\python build.py .\build .\dist
.\.venv\Scripts\python package.py .\dist\TalkingForever .\release
powershell -NoProfile -ExecutionPolicy Bypass -File tests\fixtures.ps1 .\build\fixtures
Start-Process -FilePath .\dist\TalkingForever\TalkingForever.exe -ArgumentList '--verify .\build\fixtures .\build\verification.json' -Wait
Get-Content .\build\verification.json
```

Use a dedicated build and dist directory. PyInstaller refreshes its generated TalkingForever output folder. The Windows build includes the checked Base and Small Q5_1 speech models and both TC Big translation directions. The fixture generator requires installed Microsoft English and Italian desktop voices. The fixture test reads those WAVs in memory and writes its results to the named JSON file. Use synthetic recordings for reproducible tests. The verification command never opens a microphone.

The verifier exercises the optional multilingual model when its files are already present in `verify-cache/m2m100-1.2b` next to the report. The normal portable build and its offline checks use the bundled speech and Italian ↔ English models.

Copy the complete portable folder to distribute it. Preserve the licenses and model cards. For distribution of the addon alone, archive the TalkingForever folder as the ZIP's one top-level directory, with TalkingForever.toc immediately below it. Use README.md as installation guidance and disclose the external Windows companion on the distribution page.

## Release roadmap

The first build includes core dictation, clipboard recovery, the native channel chooser, local translation and automated regression coverage. The remaining release gate is the live checklist in Validation.md. Collect results on physical Xbox, DualSense, DualShock and Switch Pro devices, including concurrent use with WoW and optional controller addons. Measure in-game frame times in comparable sessions. After live validation, compare CPU and Vulkan frame-time impact while gaming and evaluate Steam Deck/Linux foreground, tray and clipboard backends. Additional translation pairs require a pinned model, suitable license, tokenizer and bilingual fixture tests.
