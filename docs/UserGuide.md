# Talking Forever

Local voice dictation for World of Warcraft: Forever 1.60.1 on Windows x64. The addon prepares native chat. The portable companion records and transcribes on the PC. It fills the open chat draft. Review the words and press Enter to send.

Created by [Marco Trevisani](https://www.marcotrevisani.com) [(trevonerd)](https://github.com/trevonerd) for [Trevisoft](https://trevisoft.dev).

The Windows companion opens in English on a new installation. In **Settings → Speech → Interface language**, choose **English** or **Italiano** and click **Save**. Spoken language and translation have their own settings on the same tab.

## First message

1. Open TalkingForever.exe in the Windows companion folder. Keep its adjacent _internal and models folders together. The Balanced and Quality speech models and both OPUS-MT TC Big translation directions are included in the portable build.
2. Start the Forever client and enable **Talking Forever** in its AddOns list. Right-click either microphone in WoW and pick an **Automatic chat destination** such as **Party**, **Guild**, or **Last chat used**. The destination applies when the floating microphone or **Open chat for dictation** opens a new chat. **Last chat used** reopens the last channel or whisper recipient you wrote to during this login. After /reload or if that destination is unavailable, the addon asks you to choose. Left-click the minimap microphone or enter **/tf** to open addon settings. Drag the minimap microphone around the inside rim to change its saved angle.
3. Open an empty chat in the intended channel. For a whisper, open the recipient first. The name of the current channel appears above the microphone. Hover over the microphone to see the whisper recipient.
4. Press **Ctrl+Space** once, or click the floating microphone in continuous mode. Speak, pause for about **750 ms**, and continue. Each completed phrase appends to the same open draft with a space. You can begin the next phrase while the previous one is being transcribed.
5. With continuous listening, press **Enter** when the visible message is complete. Closing or sending the draft stops the microphone and discards any pending phrases. Start dictation again in the next chat. Silence length is configurable in **Settings → Advanced**.
6. Use **Shortcuts** in the companion window, click the shortcut you want to change, press and release your keys or side mouse button, and click **Save**. The keyboard, mouse and controller mappings are independent. Hold-to-talk is also available (default **Mouse4**).

With chat autofill enabled, press and hold your Talk shortcut to open the configured chat and record. Release it to fill the draft, then press **Enter** to send. To send automatically after WoW confirms the full paste, turn on **Settings → Speech → Send automatically on PTT release**. If the addon asks for a destination, choose it. To dictate hands-free with chat closed, enable **Settings → Speech → Open chat after hands-free recording**. Click the floating microphone once, speak and pause.

**Send automatically when stopping continuous listening** is a separate option in **Settings → Speech**. Pauses add text to the draft. Clicking the microphone again or pressing the continuous listening shortcut to stop sends the completed draft after WoW confirms it.

The companion pastes one phrase at a time through the Windows clipboard. It waits for the addon to acknowledge the draft before advancing. If a paste stops partway, the companion verifies the visible prefix and pastes the remaining characters. Clearing the same draft starts the unconfirmed phrase again. If a phrase will not fit, dictation stops and the text already in the input stays available to review. Switching away from WoW pauses recording. When you return to the same open input, pending phrases append after the existing text and continuous listening resumes.

**Ctrl+Shift+J** retries insertion in the same open draft. **Copy queue** (default **Ctrl+Shift+C**, also available in the companion and with **Shift + right-click** on the floating mic) transfers consecutive whole phrases that fit in a 255-byte message to the clipboard. Check the draft and paste with Ctrl+V. Remaining phrases stay queued. To append to your own existing text, use the addon's **Open chat for dictation** binding.

**Ctrl+Shift+M** cancels the phrase currently being recorded. In continuous mode, pause before the next phrase. Earlier phrases retain their place. Mute and discard is available in the tray menu. Closing the companion window minimizes it to the notification area. Choose **Exit** to quit.

## Controller and mouse

- In companion **Settings → Controls**, select the controller field for Talk, Toggle listening, or Cancel this phrase. Find **Insert queue here** and **Copy queue** under **Queue recovery**. Hold the desired buttons together and release. Use different controls for each action. Recognized SDL gamepads expose named buttons and triggers. Generic devices expose numbered buttons.
- With the companion in front, mapped controllers use D-pad Up/Down for focus, Left/Right to change a selection, A to activate a button, B to cancel, and LB/RB for settings tabs. In WoW, use the native gamepad chat controls. Assign **Open chat for dictation** using WoW's own bindings if desired.
- For controller dictation, open the intended native chat, record with your Talk binding and confirm the visible draft with WoW's native Send control. Manual clipboard recovery requires a Paste mapping or a keyboard.
- The floating microphone is part of the WoW interface. Click to open the configured chat and start listening, click again to finish, right-click to choose the automatic destination, Shift + right-click to copy, and middle-click to cancel the current phrase. Drag it to move, use its right-click menu to lock or reset the position, or hide it in **Settings → AddOns → Talking Forever**. Install the matching addon and companion together to use these clicks.
- The microphone in WoW uses the native action bar frame. Its audio indicator shares the tray icon colors. Green is listening, red is recording, yellow is preparing or transcribing, blue means a phrase awaits copying, and purple indicates an error. Click the microphone to return to a visible draft that lost focus.
- Use the addon's **Test a shortcut** button and press a key combination to see its WoW action. The companion also rejects overlapping bindings within its own controls. It observes keys without taking them away from the game.

## Speech and privacy

Select a microphone, spoken language or automatic detection. Add character names to **Names and vocabulary** as recognition hints. Whisper supplies punctuation. The recognition profiles are **Fast** (32 MB), **Balanced** (60 MB), **Quality** (190 MB) and **Precision** (574 MB). Switching to an uninstalled profile fetches a pinned, hash-verified model with progress. CPU is the default. Auto uses the bundled Vulkan runtime on a compatible driver and falls back to CPU when unavailable. The first GPU decode can take longer while the driver prepares shaders.

For Italian voice to English text, select **Italiano** as the spoken language and English as the translation target. For English voice to Italian text, choose **Italian (from English)** under **Translate to**. Both paths use dedicated OPUS-MT TC Big models. **Precision** uses Whisper Large v3 Turbo for transcription and these two translation paths. It uses Whisper Small for direct speech-to-English translation, including automatic source language. All recognition and translation run locally.

The companion reads a narrow signal along the bottom edge of the foreground game. It carries microphone clicks and temporary draft metadata, including revision, a rolling text checksum and available space. Screen samples stay in memory. The companion checks the foreground chat before issuing the Windows paste shortcut.

Always On starts off every launch. Ordinary gameplay capture requires the Forever client in front. **Test microphone** detects your voice while the companion has focus. It discards the audio after detection. During dictation, up to 16 phrase parts can wait for the current input. Closing the input discards them, including translations still in progress. Long translations are split at 240 UTF-8 bytes. A busy inference or draft queue is reported. The app requests exclusion from Windows clipboard history and cloud sync. Each automatic or manual paste replaces the clipboard text. The app clears its own clipboard after 90 seconds, on mute or on exit. Other clipboard readers can access a phrase while it is there. WoW controls the history of messages you actually send.

## Installation, update and removal

- **This installation** targets the TalkingForever folder immediately beneath the Forever client's Interface/AddOns directory. The TOC, four Lua files, Bindings.xml and license belong at that level.
- **Manual installation**. Extract the addon ZIP into the Forever client's Interface/AddOns folder. Open the portable companion from its own Windows folder. Keep it outside AddOns. A terminal, developer tools and API keys are unnecessary.
- **Scripted installation**. The source package includes install-addon.ps1. Its optional -Client argument accepts the path to the _forever_ client. It verifies the product and installed files. It updates only the listed addon files.
- **Update**. Exit the companion. Replace its portable folder and install the new addon ZIP in the same location. Restart WoW to discover a newly installed addon. If automatic startup was enabled and you move the executable, disable startup first and re-enable it at the new location.
- **Uninstall**. Disable Start at Windows sign-in if enabled, exit the tray app, and remove its portable folder and the single TalkingForever addon directory. Optional desktop preferences, downloaded models and timing logs reside in %LOCALAPPDATA%\TalkingForever. WoW stores TalkingForeverDB in its usual account SavedVariables.
- **Troubleshooting**. If the microphone is hidden, open **/tf** and check **Hide floating microphone**. If the button is visible but dictation fails, confirm the companion is running and check the selected Windows input and microphone permissions. A model checksum failure can be repaired by restoring the models folder from the package or by running with internet access for a verified download. The companion displays errors. Re-select the model and save to retry.

## Avvio rapido

In WoW fai clic sul microfono mobile per aprire la chat configurata e iniziare ad ascoltare. Un secondo clic termina l’ascolto. Il microfono sulla minimappa apre le impostazioni e si sposta lungo il bordo. In alternativa apri la chat e premi **Ctrl+Spazio** una volta o fai clic sul microfono in modalità continua. Detta, fai una breve pausa e continua a parlare: ogni frase viene aggiunta alla bozza. Premi **Invio** quando hai finito. Inviare o chiudere la bozza spegne il microfono. Riattiva la dettatura per il messaggio successivo. **Cambia tasti** nell’app permette di registrare una nuova combinazione o un pulsante laterale del mouse. Puoi regolare la pausa in **Impostazioni → Avanzate**. Per tradurre verso l’inglese con OPUS-MT TC Big seleziona **Italiano** come lingua parlata.

Se due frasi sono pronte, vengono incollate in ordine nella stessa bozza. Chiudendo la bozza vengono scartate anche le traduzioni ancora in corso. **Prova microfono** rileva la voce e scarta l’audio subito dopo il rilevamento. Per recuperare il testo negli appunti, usa **Copia coda** o **Ctrl+Maiusc+C**, controlla la bozza e premi **Ctrl+V**.

Se perdi il focus con la stessa bozza ancora aperta, l’ascolto continuo va in pausa e riprende quando torni nella chat. Con l’inserimento in chat attivo, tieni premuto il tasto per aprire la chat e registrare. Rilascialo per inserire il testo in bozza e premi **Invio** per inviarlo. Per inviarlo automaticamente dopo la conferma di WoW, attiva **Impostazioni → Voce → Invia automaticamente al rilascio del PTT**. Per dettare a mani libere a chat chiusa, attiva **Impostazioni → Voce → Apri la chat dopo la registrazione a mani libere**.

**Invia automaticamente quando fermi l’ascolto continuo** è un’opzione separata in **Impostazioni → Voce**. Le pause aggiungono testo alla bozza. Quando fermi l’ascolto con un clic sul microfono o con la scorciatoia, la bozza completa parte dopo la conferma di WoW.

See [the feasibility review](Research.md) for the feasibility matrix, [the development guide](Development.md) for architecture and builds, and [the validation notes](Validation.md) for test evidence and in-game checks. Original code is MIT licensed. Third-party notices and model attribution accompany the Windows build.
