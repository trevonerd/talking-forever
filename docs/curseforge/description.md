# Talking Forever

Dictate a message in World of Warcraft: Forever. Your words appear in the chat box, where you can edit them before sending. To translate a message, choose the language you want other players to read.

Use the 1.0.7 addon with the matching Windows x64 companion on Forever 1.60.1. Install the addon in your Forever profile and run the companion outside the game folder. Type `/tf setup` in WoW for the download address.

## Controller

Outside combat, open **Options → AddOns → Talking Forever → Gamepad**. Select **Prepare action** for **Hold to talk**, **Continuous listening**, or both. In WoW’s Macros window, drag **TF P** or **TF C** to an empty Gamepad slot. You can also select the macro and choose **Bind to Gamepad Action Bar**.

Hold **TF P** (push-to-talk) while speaking and release it to finish. Press **TF C** (continuous listening) once to start and again to stop. If chat has focus, use **Stop listening** above the draft.

Use the D-pad to choose a destination. On the Xbox layout, A uses it once, X keeps it for the session and B closes the picker. Review the draft and use WoW’s **Send** control. To discard a phrase while talking, assign a separate pad button to **Cancel this phrase** in the companion.

![Voice macros on the WoW Gamepad bar](https://raw.githubusercontent.com/trevonerd/talking-forever/main/docs/wow/wow-controller-macros.jpg)

## Mouse and keyboard

On first launch, choose how you want to talk and which controls to use. With the new defaults, hold F6 to talk, press F7 to discard the current phrase, or press F8 to toggle continuous listening. Updates keep your saved shortcuts.

Right-click the floating microphone to choose a channel. Middle-click it to cancel a phrase. Click the typing box in WIM and use your usual dictation shortcut. The focused whisper takes priority over the selected channel, including multiline WIM conversations and WIM Battle.net whispers with an identified recipient.

## Microphone and downloads

The microphone starts off. Automatic sending is optional, with separate settings for single recordings and continuous listening. Use **Test microphone** in the companion to check your input or preview a translation before playing.

The default Balanced speech model requires a one-time 60 MB download. Once your selected models are installed, speech recognition and translation run on your PC. The companion uses the Windows clipboard to fill the draft and reads a small on-screen signal from the addon to check the destination.

Created by Marco Trevisani (trevonerd) for Trevisoft. Original code is available under the MIT License.
