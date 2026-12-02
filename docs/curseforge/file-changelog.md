## Talking Forever 1.0.7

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
