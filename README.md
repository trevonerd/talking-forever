<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/wordmark-dark.svg">
  <img src="docs/wordmark.svg" width="540" alt="Talking Forever">
</picture>

# Voice typing and translation for WoW Forever

Talking Forever lets you dictate into **World of Warcraft: Forever** chat. Hold your talk shortcut, speak and release it to fill a draft in native chat or a WIM character whisper. Keep the original language or choose a translation target. The Windows companion processes audio on your PC.

**[GitHub Releases](https://github.com/trevonerd/talking-forever/releases)** · [User guide](docs/UserGuide.md) · [Build from source](docs/Development.md) · [Changelog](CHANGELOG.md)

![Talking Forever desktop companion with microphone controls and the English interface](docs/companion.png)

## In-game screenshots

![Talking Forever's floating microphone in WoW, set to Say](docs/wow/wow-microphone.jpg)

[Chat destination menu](docs/wow/wow-chat-destination.jpg) · [Addon options](docs/wow/wow-addon-options.jpg)

## Install

The **Talking Forever 1.0.3 addon** works with the **1.0.2 Windows companion**. Talking Forever targets **World of Warcraft: Forever 1.60.1** on Windows x64, build **1.60.1.71139**, product `wowf`, interface `16001`.

1. Install the addon on your Forever client. For manual installs, copy the `TalkingForever` folder from the addon ZIP into `_forever_/Interface/AddOns/`. The final path must be `TalkingForever/TalkingForever.toc` directly under `AddOns`.
2. Choose the **Windows setup** (about 68 MB) or the **portable ZIP** (about 81 MB). Setup opens in English with an Italian option, installs for your Windows account and adds the companion to Start. For the ZIP, extract the full folder outside the game directory and launch `TalkingForever.exe`. Setup offers the default **Balanced** speech model as a separate 60 MB download. If you skip it or use the ZIP, the companion downloads your speech model when you first open it. [Companion downloads](https://github.com/trevonerd/talking-forever/releases/tag/v1.0.2)
3. Enable **Talking Forever** in the WoW AddOns list. If WoW doesn't detect the companion at login, it opens a popup with the download link. Click **Select link**, then press **Ctrl+C** to copy it. Type **`/tf setup`** to reopen the popup. With the companion running, bring WoW to the foreground and wait for the connection message before dictating.
4. With automatic sending off, review the draft and press **Enter**. When automatic sending is on in continuous mode, each phrase is sent as its own message. Left-click the minimap microphone for addon settings. The floating microphone is part of the WoW interface and starts listening on left-click. Right-click either microphone to choose the automatic chat destination.

Speech profiles download once when selected. The dedicated Italian ↔ English translation models are about **238 MB per direction**. Many other translation pairs share a **1.26 GB** model. Once your chosen models are on disk, the companion transcribes and translates offline. [Model sizes and options](docs/UserGuide.md#speech-and-privacy)

The companion checks GitHub when it starts and downloads newer Windows setups in the background. Click **Install update** when the setup is ready or check manually under **Settings → Advanced → Updates**. Update the WoW addon separately.

## Controls

| Action | Default |
| --- | --- |
| Hold to talk | Mouse 4 |
| Toggle continuous listening | Ctrl + Space |
| Cancel the phrase being recorded | Ctrl + Shift + M |

Change keyboard, mouse or controller bindings under **Edit shortcuts**. To switch between English and Italian, open **Settings → Speech → Interface language** and click **Save** after choosing a language.

## How delivery works

Speech recognition and translation run on the PC. When the text is ready, the companion opens or uses the intended chat and checks the draft before sending. In continuous mode, automatic sending opens a fresh draft for each phrase in the same destination. With automatic sending off, phrases append to one draft until you press **Enter**. **Settings → Speech** controls automatic sending separately for single recordings and continuous mode. **Test microphone** shows your transcript and selected translation in the companion.

## Development

The `TalkingForever/` directory contains the installable Lua addon. `companion/` contains the Python desktop app, and `tests/` covers speech, Windows integration and addon behavior. Build and test instructions are in the [development guide](docs/Development.md). See the [validation notes](docs/Validation.md) for coverage and the [contributing guide](CONTRIBUTING.md) for reporting issues.

Created by [Marco Trevisani](https://www.marcotrevisani.com) [(trevonerd)](https://github.com/trevonerd) for [Trevisoft](https://trevisoft.dev). Original code is distributed under the [MIT License](LICENSE). Libraries and downloadable models have their own [licenses and attribution](THIRD-PARTY.md).
