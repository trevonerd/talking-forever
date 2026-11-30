# Talking Forever

Local voice dictation for World of Warcraft: Forever 1.60.1 on Windows x64. The addon prepares native chat. The portable companion records and transcribes on the PC. It fills the open chat draft. Review the words and press Enter to send.

Created by [Marco Trevisani](https://www.marcotrevisani.com) [(trevonerd)](https://github.com/trevonerd) for [Trevisoft](https://trevisoft.dev).

The Windows companion opens in English on a new installation. In **Settings → Speech → Interface language**, choose English or Italian and click **Save**. Spoken language and translation have their own settings on the same tab.

## First message

1. Open Talking Forever from Start if you used setup. If you downloaded the ZIP, extract the full folder and run `TalkingForever.exe` there. On a clean profile, the default **Balanced** speech model needs a one-time 60 MB download. Setup can download it for you. With the ZIP, the companion downloads it the first time you open the app.
2. Start the Forever client and enable **Talking Forever** in its AddOns list. With the matching companion running, return to WoW outside combat and close any open chat input. Wait for the addon to confirm the connection and reveal both microphones. If the app is still missing, WoW shows setup instructions after login and repeats them every ten minutes. Type **`/tf setup`** to show the download address again. Right-click either microphone and pick an **Automatic chat destination** such as **Party**, **Guild**, or **Last chat used**. **Last chat used** reopens the last channel or whisper recipient you wrote to during this login. After /reload or if that destination is unavailable, the addon asks you to choose. Left-click the minimap microphone or enter **/tf** to open addon settings. Drag the minimap microphone around the inside rim to change its saved angle.
3. Hold **Mouse4**, speak, and release. The companion processes the recording, opens the selected chat and fills the draft. **Send automatically after a single recording** sends the confirmed draft. With that setting off, press **Enter** yourself.
4. Press **Ctrl+Space** or click the floating microphone in continuous mode. A pause of about **750 ms** ends a phrase. You can keep speaking while the companion processes it.
5. With **Send each phrase in continuous mode** on, each phrase is a separate message and the next phrase opens a fresh draft in the same destination. When chat asks you to choose a destination, choose it for the first message. With the option off, phrases build one draft for you to send with **Enter**.
6. Press **Ctrl+Space** or click the floating microphone again to finish listening. **Ctrl+Shift+M** cancels the current recording. Edit the shortcuts in the companion if needed.

The companion verifies the chat after pasting. If text does not fit, it stops and lets you review the open draft. Leaving WoW or closing a manual draft ends the current dictation.

### WIM character whispers

When WIM is enabled, focus the typing box in the character conversation you want and dictate as usual. The companion checks the same recipient before pasting and before automatic sending. WIM handles Enter and its own focus setting. When WIM's whisper interception is enabled, a new character whisper also opens there. This integration covers character whispers.

## Controller and mouse

- In companion **Settings → Controls**, select the controller field for Talk, Toggle listening, or Cancel this phrase. Hold the desired buttons together and release. Use different controls for each action. Recognized SDL gamepads expose named buttons and triggers. Generic devices expose numbered buttons.
- With the companion in front, mapped controllers use D-pad Up/Down for focus, Left/Right to change a selection, A to activate a button, B to cancel, and LB/RB for settings tabs. In WoW, use the native gamepad chat controls. Assign **Open chat for dictation** using WoW's own bindings if desired.
- For controller dictation, open the intended native chat, record with your Talk binding and confirm the visible draft with WoW's native Send control.
- The floating microphone is part of the WoW interface. It hides while the world map is open and returns to its saved position when the map closes. Click to start listening, click again to finish, right-click to choose the chat destination, and middle-click to cancel the current phrase. Drag it to move, use its right-click menu to lock or reset the position, or hide it in **Settings → AddOns → Talking Forever**. Install the matching addon and companion together to use these clicks.
- The microphone in WoW uses the native action bar frame. Its audio indicator shares the tray icon colors. Green is listening, red is recording, yellow is preparing or transcribing, blue means the companion is writing into chat, and purple indicates an error. Click the microphone to return to a visible draft that lost focus.
- Use the addon's **Test a shortcut** button and press a key combination to see its WoW action. The companion also rejects overlapping bindings within its own controls. It observes keys without taking them away from the game.

## Speech and privacy

Select a microphone, spoken language or automatic detection. Whisper uses a built-in WoW glossary that covers **Tauren**, **Orgrimmar**, classes, races, places, bosses and terms such as **DPS**, **LFG** and **aggro**. With English or Italian selected, it uses local spellings such as **Shaman** or **Sciamano**. It weighs those spellings alongside what it hears. The recognition profiles are **Fast** (32 MB), **Balanced** (60 MB), **Quality** (190 MB) and **Precision** (574 MB). Switching to an uninstalled profile fetches a pinned, hash-verified model with progress. CPU is the default. Auto uses the bundled Vulkan runtime on a compatible driver and falls back to CPU when unavailable. The first GPU decode can take longer while the driver prepares shaders.

**Spoken language** is the language you speak. Choose it explicitly when you know it, especially for short phrases. **Translate to** selects the chat output. Choose **Off · transcription only** to keep the original language. Choosing the same source and target also keeps the original. **Interface language** controls the app’s menus separately.

Select the source explicitly to use the dedicated Italian ↔ English OPUS-MT models. Each direction downloads about 238 MB the first time you select it. For other sources into English, Whisper can translate the audio directly. **Precision** uses the Turbo model for transcription and Whisper Small for direct audio-to-English translation. Other supported translation pairs share one 1.26 GB M2M100 download. Choose a spoken language supported by both Whisper and M2M100 for this route. Once your selected models are on disk, recognition and translation run offline.

For a first test, keep **Balanced**, select the language you speak, turn translation off and review a native draft. Try **Quality** if names or short phrases are frequently misheard. **Precision** is an optional larger model. Review translated messages in chat before sending, especially names and short commands.

The companion reads a narrow signal along the bottom edge of the foreground game. It carries microphone clicks and temporary draft metadata, including revision, a rolling text checksum and available space. Screen samples stay in memory. The companion checks the foreground chat before issuing the Windows paste shortcut.

Always On starts off every launch. Ordinary gameplay capture requires the Forever client in front. To try recognition, click **Test microphone** in the companion, say a short phrase and pause. The test shows that it heard your voice, then displays the original text and the translation if a target is selected. **End test** stops recording and restores the compact window. Test results stay in the companion. The app discards the test audio after processing. The companion version is shown in the footer.

The companion can process one phrase while you record the next. It reports processing delays and checks the game’s message limit before pasting. The app requests exclusion from Windows clipboard history and cloud sync. Pasting into WoW replaces the clipboard text. The app clears its own clipboard after 90 seconds, on mute or on exit. Other clipboard readers can access a phrase while it is there. WoW controls the history of messages you actually send.

## Settings reference

| Speech setting | What it does |
| --- | --- |
| Microphone | Select the input device or follow the Windows default. Test it from the main window. |
| Spoken language | Set the source language or let Whisper detect it. |
| Translate to | Set the language written to chat. Turn it off for transcription. |
| Recognition model | Fast prioritizes speed, Balanced is the default, Quality and Precision trade more resources for stronger recognition. The sizes are model download sizes. |
| Microphone click | In WoW, **Record one phrase** uses one click to start and another to finish. **Continuous listening** splits phrases at pauses and keeps listening until stopped. |
| Send automatically after a single recording | Submit the confirmed message after a hold-to-talk or single-click recording. Off by default. |
| Send each phrase in continuous mode | Submit each confirmed phrase in its own draft. Leave it off to build a single draft for manual sending. |
| Interface language | Switch the companion menus between English and Italian. |

| Controls | Default and effect |
| --- | --- |
| Hold to talk | **Mouse4**. Hold to capture and release to finish the phrase. |
| Continuous listening | **Ctrl+Space**. Start or stop listening. |
| Cancel this phrase | **Ctrl+Shift+M**. Discard the recording in progress. |
| Keyboard / mouse and Controller | Configure each input independently. Select a field, press and release the combination, then save. **×** clears it. |

| Advanced setting | What it does |
| --- | --- |
| Acceleration | **CPU** is the default. **Automatic** uses compatible Vulkan hardware when available. This setting applies to Whisper recognition. |
| Silence before processing | A pause of **750 ms** ends the phrase by default. Raise it if speech is split too early. |
| Minimum voice level | **−48 dBFS** by default. Move toward 0 to ignore quieter sounds, or toward −65 to pick up a quieter voice. |
| Log transcription times | Save inference timings on the PC for troubleshooting. |
| Start in tray at Windows sign-in | Start the companion in the notification area with the microphone off. |

In WoW, **`/tf`** opens the addon's settings. **Let Talking Forever open and fill WoW chat** controls the addon’s chat integration. The two **Hide** options control the minimap and floating microphones independently. **Automatic chat destination** chooses where to open a new chat. **Test a shortcut** displays WoW's current action for a key or button. The microphone's right-click menu also lets you lock or reset its position.

## Installation, update and removal

- **CurseForge**. Select the **Forever** installation of World of Warcraft and install Talking Forever. Voice dictation also requires the matching Windows companion. Extract its separate ZIP and run `TalkingForever.exe`.
- **Addon installation**. Copy the `TalkingForever` addon folder from the release's source archive into the Forever client's `Interface/AddOns` folder. The final path is `_forever_/Interface/AddOns/TalkingForever/TalkingForever.toc`.
- **Windows companion**. Run the setup and choose English or Italian. Setup installs for your Windows account and offers the Balanced model download and a desktop shortcut. The Start menu shortcut is included. To use the portable ZIP, extract the full folder outside AddOns and open `TalkingForever.exe` there. If launch at Windows sign-in was enabled, setup points it at the installed copy.
- **Scripted installation**. The source package includes install-addon.ps1. Its optional -Client argument accepts the path to the _forever_ client. It verifies the product and installed files. It updates only the listed addon files.
- **Update**. The companion checks GitHub at startup and predownloads the latest setup when a newer stable version is available. Use **Settings → Advanced → Updates → Check for updates** at any time. Click **Install update** on the dashboard, in Advanced settings or in the notification area to open the verified setup. Setup updates its existing installation or installs a copy in Start when opened from the portable app. To stay portable, replace the portable folder with the latest ZIP. Replace the addon folder separately and restart WoW.
- **Uninstall**. Exit the tray app. Remove an installed companion from Windows **Installed apps**, or disable launch at sign-in and remove the portable folder. To remove the addon, delete its `TalkingForever` directory from `AddOns`. User preferences, downloaded model cache and timing logs reside in `%LOCALAPPDATA%\TalkingForever`. WoW stores TalkingForeverDB in its usual account SavedVariables.
- **Troubleshooting**. If the microphone is hidden, open **/tf** and check **Hide floating microphone**. If dictation fails, confirm the companion is running and check the Windows input and microphone permissions. For a model download or checksum error, connect to the internet, re-select the model and save to retry. If a download fails during setup, clear the Balanced model checkbox and let the companion download it when you open the app.

See [the feasibility review](Research.md) for the feasibility matrix, [the development guide](Development.md) for architecture and builds, and [the validation notes](Validation.md) for test evidence and in-game checks. Original code is MIT licensed. Third-party notices and model attribution accompany the Windows build.
