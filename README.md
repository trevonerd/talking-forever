# Talking Forever

Dictate into **World of Warcraft: Forever** chat. Hold your talk button, speak, and release. Talking Forever puts your words in a draft you can check before sending. You can also translate the draft into another language.

[Project website](https://trevonerd.github.io/talking-forever/) · [Install the WoW addon on CurseForge](https://www.curseforge.com/wow/addons/talking-forever) · [Download the Windows companion](https://github.com/trevonerd/talking-forever/releases/tag/v1.0.2)

![Talking Forever in WoW with its floating microphone and a sample message about the bank in Orgrimmar](docs/wow/wow-mic-and-chat.png)

[Chat destination menu](docs/wow/wow-chat-destination.png) · [In-game setup popup](docs/wow/wow-setup-popup.png) · [Addon options](docs/wow/wow-addon-options.jpg) · [Windows companion](docs/companion.png)

## Install

The 1.0.3 addon requires WoW Forever 1.60.1 and the 1.0.2 Windows x64 companion.

1. Install Talking Forever in the Forever profile on CurseForge. For a manual install, extract the addon ZIP so `_forever_/Interface/AddOns/TalkingForever/TalkingForever.toc` exists.
2. Run the Windows setup (about 68 MB) or extract the portable ZIP (about 81 MB) outside the game directory and open `TalkingForever.exe`. The app and installer are available in English and Italian.
3. Enable the addon and enter WoW with the companion running. Wait for the microphone button to appear. If the app is closed, WoW shows a download popup. Type `/tf setup` to open it again.
4. Outside combat, hold **Mouse4**, say a short phrase, and release. Check the draft, then press **Enter**.

## Controls

| Action | Default |
| --- | --- |
| Hold to talk | Mouse4 |
| Toggle continuous listening | Ctrl + Space |
| Cancel the phrase being recorded | Ctrl + Shift + M |

Right-click either microphone to choose the chat channel. For a WIM character whisper, click the typing box for that recipient before dictating. The companion's **Edit shortcuts** menu lets you change keyboard, mouse, and controller bindings.

In continuous mode, phrases build up in one draft. Turn on **Send each phrase in continuous mode** in **Settings → Speech** if you want to send each phrase separately. Automatic sending is off by default in both modes.

## Model downloads

Setup offers to download the default Balanced speech model (about 60 MB). The portable app downloads it on the first launch if needed. Other models download when you select them. Italian ↔ English translation needs about 238 MB per direction. Many other language pairs share a 1.26 GB model. Speech recognition and translation run on your PC once the selected models are installed. [Model sizes and options](docs/UserGuide.md#speech-and-privacy)

The Windows companion checks for newer setups on launch. To check manually, open **Settings → Advanced → Updates**. Update the addon through CurseForge.

## Development

[User guide](docs/UserGuide.md) · [Build from source](docs/Development.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Created by Marco Trevisani (trevonerd) for Trevisoft. [MIT license](LICENSE) · [Third-party notices](THIRD-PARTY.md)
