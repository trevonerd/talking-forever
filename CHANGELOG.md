# Changelog

## 1.0.11-alpha.1

- Keep local translation, single-recording auto-send, continuous auto-send, manual drafts, controller actions and WIM integration.
- Locate the moving microphone using a small fixed position marker. Recovery no longer captures or searches the whole game window. Start pasting as soon as the requested draft is confirmed.
- Keep existing typed text under manual control. Stop if a new chat unexpectedly takes focus, the window changes or the closed-chat signal disappears for a sustained interval. Require a matching send attempt before repeating a closed chat.
- Handle cancellation at a pause boundary, overlapping controller actions, controller disconnection, destination picker dismissal and incomplete pastes. Keep saved controller whisper targets in memory only.
- Improve settings validation, audio device labels, timing logs, update handling and the installer folder check. Use a separate Windows alpha installation and settings profile.

## 1.0.10

- Windows Setup now checks whether your account can write to the selected folder. If Windows denies access (error 5), you can choose another folder on the same drive before installation starts.
- The addon version matches the Windows companion. In-game behavior is unchanged.

## 1.0.9

- The floating microphone stays behind the shop, character menus, and other WoW windows. Opening the world map leaves the microphone visible wherever the map does not cover it.

## 1.0.8

- The addon gives the Windows companion time to connect after the world loads. If it is still missing, the download popup appears once per UI session when chat and controls are idle.
- Open the copyable download link with **Download companion** in the addon options or with `/tf setup`, including in Gamepad mode. The minimap button opens the settings even before the companion connects.

## 1.0.7

Changes since the previous public GitHub release, 1.0.2. Use addon and Windows companion 1.0.7 together on WoW Forever 1.60.1.

### Native Gamepad action bar

- **Assign the actions outside combat.** Open **Options → AddOns → Talking Forever → Gamepad**. Select **Prepare action** for **Hold to talk**, **Continuous listening**, or both. In WoW’s **Macros** window, drag each prepared macro to an empty Gamepad slot or select **Bind to Gamepad Action Bar**.
- **TF P · Push-to-talk.** Hold the assigned slot while speaking. Release it to finish recording and transcribe. To discard a phrase while holding the slot, bind a separate controller button to **Cancel this phrase** in the Windows companion.
- **TF C · Continuous listening.** Press the slot once to start. A pause in speech ends each phrase. Press the slot again to finish. When the draft has focus, use the gamepad cursor to select **Stop listening** above it.
- **Choose the recipient.** With **Choose each time**, cycle with the D-pad. On the Xbox layout, **A** uses the destination once, **X** keeps it until login or UI reload, and **B** closes the picker. Choices include available group and guild chats, joined channels, a whisper to your current player target, and your last chat if it was a character whisper.
- **Review and send.** Both modes default to manual sending. Use WoW’s **Send** control after reviewing the draft. The companion has separate automatic-send settings for single recordings and continuous listening. In continuous mode, manual sending lets several phrases accumulate in one draft. Automatic sending sends each phrase individually.

### Whispers and WIM

- Start dictation with the cursor in a native character whisper or a WIM whisper to keep that recipient even when another channel is selected. WIM support includes multiline input and Battle.net conversations when WIM can identify the account. Changing recipients invalidates the previous draft.

### Companion setup and shortcuts

- On first launch, choose talk and cancel controls. New keyboard defaults are **F6** for push-to-talk, **F7** to cancel a phrase, and **F8** to toggle continuous listening. Updates preserve saved shortcuts.
- Cancelling a held mouse recording keeps the microphone off until the talk button is released. In continuous mode, cancellation discards the current phrase and listening resumes after a pause.
- Use `/tf setup` for the Windows companion download address. In Gamepad mode, WoW prints it in chat.

## 1.0.6

- Shorten the Gamepad bar labels to TF P (push-to-talk) and TF C (continuous listening). Existing voice macros are renamed in place when the new name is free.
- Choose talk and cancel controls in the Windows companion on first launch. Existing profiles keep their shortcuts across updates. New keyboard defaults are F6 for push-to-talk, F7 for cancel and F8 for continuous listening.
- Keep push-to-talk cancelled when the player releases the cancel shortcut before the talk button.
- Show the GitHub Releases address in the in-game setup command.

## 1.0.5

- Keep the connection signal inside the visible game window when WoW extends past the display.
- Use Gamepad actions with the native macro assignment menu and keep addon settings, setup notices and destination controls out of Blizzard's Gamepad popup and menu flows.
- Give prepared Gamepad macros distinct built-in icons and support dragging them onto empty slots from WoW's Macros window.

## 1.0.4

- Prepare **Hold to talk** and **Continuous listening** from the addon settings and assign them through WoW Forever’s native Gamepad macro menu. The actions use their respective automatic send preferences in the companion.

## 1.0.3

- WoW opens a popup with a copyable link if the Windows companion isn't detected at login. Use `/tf setup` to reopen it.
- When the companion connects, the popup closes and the addon shows its version in chat.

## 1.0.2

- The companion checks GitHub at startup and predownloads newer Windows setups. Open the verified setup from the dashboard or tray, or check manually in Settings.

## 1.0.1

- The floating microphone and its status light hide while the world map is open. The microphone returns to its saved position when the map closes.
- Dictate into character whispers in WIM, including windows configured to keep focus after sending.
- Expand the speech glossary with Tauren, the playable races and classes, bosses, landmarks and group chat terms. English and Italian get their local spellings.

## 1.0.0

- A built-in WoW glossary gives Whisper common place names, character names and game terms automatically.
- Choose from 100 translation targets. The companion downloads the models for your chosen speech profile and translation pair, then runs them locally.
- The Windows companion ships as an English/Italian setup and a portable ZIP. Setup can download the default 60 MB speech model during installation.
- First-login chat instructions point to the Windows companion. The in-game microphones appear after WoW detects the running companion, and **`/tf setup`** shows the download address again.
- The floating microphone uses the WoW action bar frame, shows the draft destination and restores focus to a paused draft on left-click. The draft signal is tucked along the bottom edge.
- Italian and English translation process each sentence in a spoken phrase. The optional Precision profile adds Whisper Large v3 Turbo for transcription and the dedicated translation paths.
- The addon owns the floating microphone, its saved position, and the automatic chat destination menu. Right-click either microphone to set the destination for the next draft.
- Hold-to-talk processes the recording on release, then opens and fills the draft. Automatic sending is optional.
- Continuous listening sends a separate message per phrase when automatic sending is on, or appends to the same draft for manual sending.
- The microphone test shows detected voice, the transcript and any selected translation. Ending the test restores the compact dashboard.
- The dashboard footer shows the companion version, and the interface language is set under Settings.
- The addon microphone sits just outside the minimap rim.

## 0.4.3

The dashboard uses the same wordmark as the README. Its microphone shield also appears in the Windows executable, title bar, system tray and floating control. The colored dot continues to show the microphone state.

## 0.4.2

The Windows companion defaults to English. The dashboard language selector switches between English and Italian immediately and saves the choice. The footer credits Marco Trevisani (trevonerd) for Trevisoft and links to the author, GitHub profile and studio.

## 0.4.1

The minimap glyph, background and visible opening of the Blizzard tracking ring share a common center at both button sizes.

## 0.4.0

The minimap uses the native tracking border around the microphone glyph. WoW chat destinations now use a dropdown, and the shortcut checker accepts a physical key or button. The desktop dashboard groups three voice actions and shows the queued draft when needed. Cancelling a recording preserves earlier phrases and continuous listening resumes after the pause.

## 0.3.6

A stable partial paste with a matching UTF-8 prefix resumes at the next missing character. Clearing the draft restarts the unconfirmed phrase. Later recordings continue after receipt of the full phrase.

## 0.3.5

Both microphone buttons use the simplified circular microphone. The minimap button opens settings and stays on the map rim. A click on the floating Windows microphone starts capture and requests the configured chat through the addon’s native draft binding.

## 0.3.4

The companion delivers translated phrases in order using native paste. The addon acknowledges each draft with a length and a text checksum. Reopening the same destination resumes eligible phrases. Switching windows preserves queued phrases and pending translations. Insert queue here selects a new destination, and Copy queue groups waiting phrases for manual paste.

## 0.3.3 · 2026-11-27

The minimap launcher uses Blizzard's microphone glyph, tracking border and zoom-button highlight. Drag it around the outside edge or farther away. The saved position follows minimap scale and size. The destination setting explains how an open draft takes precedence and how Last chat used handles a whisper.

## 0.3.2 · 2026-11-27

The addon accepts a focused chat box containing only whitespace as a new voice draft. Its existing bytes still count toward the capacity and delivery receipt. In particular, a space left by the listening shortcut no longer sends the first phrase to clipboard recovery. The 0.3.2 companion also waits briefly if the badge disappears or no character has been dispatched yet. It consumes an insertion only after the draft acknowledges the new text length, then proceeds to the next translated phrase. Up to 16 audio segments can await processing.

## 0.3.1 · 2026-11-27

A bronze microphone medallion now identifies Talking Forever on the minimap, in the addon list, on the Windows tray and in the microphone overlay. A colored lamp on the companion icon indicates its current state.

<details><summary>Illustrazione · prompt ImageGen</summary>

Create a single original square game UI icon for Talking Forever, Warcraft-style hand-painted inventory art. An immediately recognizable upright vintage speaking microphone forged by a dwarven artisan, front facing, slightly faceted, with a squat capsule grille of THREE unmistakable broad horizontal dark vents, warm ivory highlights on aged gilded bronze, a cool turquoise arcane glow behind the slots, and massive brass U-shaped swivel cradle, short stem, broad foot. Set within a fully round dark petrol enamel medallion with a subtly beveled, worn hammered brass rim. Strong classic fantasy brush strokes, angular metal facets, heroic silhouette readable at 28px, tiny restrained blue reflected light. The microphone fills 80% of the medallion and the medallion fills 95% of the square with transparent corners. No text, no lettering, no logos, no UI widgets, no status dot. Single straight-on circular badge on real transparent background.

</details>

## 0.3.0 · 2026-11-27

Continuous listening appends successive utterances to the same confirmed draft. Recovery phrases no longer block the queue. Shortcuts can be captured from the main window. Hold-to-talk retains 360 ms after release. The package includes Whisper Small and dedicated Italian–English OPUS-MT TC Big models in both directions.

## 0.2.0 · 2026-11-26

Open the intended chat, dictate and press Enter to send the reviewed draft. The addon displays a localized focus indicator. The companion verifies that the same foreground draft still has room and confirms the length after insertion. F9 remains available for manual recovery.

## 0.1.0 · 2026-11-26

First Windows x64 build targeting Forever 1.60.1, interface 16001. Includes a native chat destination chooser, keyboard and gamepad bindings, local multilingual dictation, continuous listening, an optional microphone overlay, and offline translation for Italian and English. Clipboard paste and message submission are player-controlled.
