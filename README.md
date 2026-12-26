# Talking Forever

> **1.0.11-alpha.1 for WoW Forever 1.60.1** · [Get the matching alpha addon and Windows companion](https://github.com/trevonerd/talking-forever/releases/tag/v1.0.11-alpha.1). Quit the stable companion first and replace the addon folder. For testing, use the portable ZIP or the separate alpha installer. Choose your speech, translation and auto-send preferences in the alpha profile. The stable links below are for returning to 1.0.10.

Dictate into **World of Warcraft: Forever** chat. Hold your talk button, speak, and release. Talking Forever puts your words in a draft you can check before sending. You can also translate the draft into another language.

[Project website](https://trevonerd.github.io/talking-forever/) · [Install the WoW addon on CurseForge](https://www.curseforge.com/wow/addons/talking-forever) · [Download the latest Windows companion](https://github.com/trevonerd/talking-forever/releases/latest)

![Talking Forever in WoW with the floating microphone and a draft at Sun Rock Retreat](docs/wow/wow-mic-and-chat.png)

[Chat destination menu](docs/wow/wow-chat-destination.png) · [Addon options](docs/wow/wow-addon-options.jpg) · [Windows companion](docs/companion.png)

## Install

Use matching addon and Windows companion versions for the Gamepad action bar.

1. Install Talking Forever in the Forever profile on CurseForge. For a manual install, extract the addon ZIP so `_forever_/Interface/AddOns/TalkingForever/TalkingForever.toc` exists.
2. Run the Windows setup or extract the portable ZIP outside the game directory and open `TalkingForever.exe`. The app and installer are available in English and Italian.
3. Enable the addon and enter WoW. The floating microphone appears when the companion connects. If the companion is missing at login, a popup shows the download link. Reopen it from **Download companion** in the addon options or with `/tf setup`.
4. Outside combat, hold **F6**, say a short phrase, and release. Check the draft, then press **Enter**.

## Play with a controller

Outside combat, open **Options → AddOns → Talking Forever → Gamepad**. Select **Prepare action** for **Hold to talk**, **Continuous listening**, or both. In WoW’s Macros window, drag **TF P** or **TF C** to an empty Gamepad slot. You can also select the macro and choose **Bind to Gamepad Action Bar**.

Hold **TF P** (push-to-talk) while speaking and release it to finish. Press **TF C** (continuous listening) once to start and again to stop. If chat has focus, use **Stop listening** above the draft.

Use the D-pad to choose a destination. On the Xbox layout, A uses it once, X keeps it for the session and B closes the picker. Review the draft and use WoW’s **Send** control. To discard a phrase while talking, assign a separate pad button to **Cancel this phrase** in the companion.

![Voice macros on the WoW Forever Gamepad action bar](docs/wow/wow-controller-macros.jpg)

## Keyboard defaults

On first launch, choose hold-to-talk or continuous listening. Press the key, mouse button or controller button you want for talking, then choose another for cancelling. Choose **Use defaults** to keep the keyboard bindings below. Existing profiles keep their settings.

| Action | Default |
| --- | --- |
| Hold to talk | F6 |
| Toggle continuous listening | F8 |
| Cancel the phrase being recorded | F7 |

In keyboard mode, right-click either microphone to choose the chat channel. Click the typing box in WIM and use your usual dictation shortcut. The focused whisper takes priority over the selected channel, including multiline WIM conversations and WIM Battle.net whispers with an identified recipient. The companion's **Edit shortcuts** menu lets you change keyboard, mouse, and controller bindings.

In continuous mode, phrases build up in one draft. Turn on **Send each phrase in continuous mode** in **Settings → Speech** if you want to send each phrase separately. Automatic sending is off by default in both modes.

## Model downloads

Setup offers to download the default Balanced speech model (about 60 MB). The portable app downloads it on the first launch if needed. Other models download when you select them. Italian ↔ English translation needs about 238 MB per direction. Many other language pairs share a 1.26 GB model. Speech recognition and translation run on your PC once the selected models are installed. [Model sizes and options](docs/UserGuide.md#speech-and-privacy)

The Windows companion checks for newer setups on launch. To check manually, open **Settings → Advanced → Updates**. Update the addon through CurseForge.

## Development

[User guide](docs/UserGuide.md) · [Build from source](docs/Development.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Created by Marco Trevisani (trevonerd) for Trevisoft. [MIT license](LICENSE) · [Third-party notices](THIRD-PARTY.md)
