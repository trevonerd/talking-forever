<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/wordmark-dark.svg">
    <img src="docs/wordmark.svg" width="540" alt="Talking Forever">
  </picture>
</h1>

Dictate into the native chat in **World of Warcraft: Forever**. Hold your talk shortcut to open chat and dictate. Release it to fill the draft, then press **Enter** to send. Choose **English → Italian**, **Italian → English** or transcription in the language you speak. The Windows companion runs offline and uses the addon to check that each phrase reached your open chat draft.

**[Download the latest release](https://github.com/trevonerd/talking-forever/releases/latest)** · [User guide](docs/UserGuide.md) · [Build from source](docs/Development.md) · [Changelog](CHANGELOG.md)

![Talking Forever desktop companion with microphone controls and the English interface](docs/companion.png)

## Install

The latest packaged release pairs **Windows companion 0.4.3** with **addon 0.4.1**. The newer features described here are available when building from the source on `main`. Talking Forever targets the Windows x64 Forever client, build **1.60.1.71139**, product `wowf`, interface `16001`.

1. Download both ZIP files from the release. Extract the addon into `_forever_/Interface/AddOns/`. The final path must be `TalkingForever/TalkingForever.toc` directly under `AddOns`.
2. Extract the Windows ZIP to its own folder outside the game directory. Keep the full folder together and launch `TalkingForever.exe`. The portable download is about **752 MB** and includes the Balanced and Quality speech models and both translation directions.
3. Enable **Talking Forever** in the WoW AddOns list. Open the intended chat outside combat, toggle listening and speak. A short pause ends a phrase. You can continue talking while it is translated.
4. With continuous listening, review the draft and press **Enter** to send. Left-click the minimap microphone for addon settings. The floating microphone is part of the WoW interface and starts listening on left-click. Right-click either microphone to choose the automatic chat destination.

## Controls

| Action | Default |
| --- | --- |
| Hold to talk | Mouse 4 |
| Toggle continuous listening | Ctrl + Space |
| Cancel the phrase being recorded | Ctrl + Shift + M |

Change keyboard, mouse or controller bindings under **Edit shortcuts**. To switch between English and Italian, open **Settings → Speech → Interface language** and click **Save** after choosing a language.

## How delivery works

Speech recognition and translation run on the PC. The companion pastes into the focused Forever chat and checks the addon's visible draft indicator before advancing the queue. If a paste stops partway, it can verify the prefix and resume at the missing characters. Sending or closing the input turns off the microphone and discards outstanding phrases. Returning to the same open input resumes delivery after the existing text. Under **Settings → Speech**, you can open chat after hands-free recording and configure automatic sending separately for PTT release and stopping continuous listening. **Test microphone** only checks whether it hears your voice.

## Development

The `TalkingForever/` directory contains the installable Lua addon. `companion/` contains the Python desktop app, and `tests/` covers the voice queue, Windows integration and addon behavior. Build and test instructions are in the [development guide](docs/Development.md). See the [validation notes](docs/Validation.md) for coverage and the [contributing guide](CONTRIBUTING.md) for reporting issues.

Created by [Marco Trevisani](https://www.marcotrevisani.com) [(trevonerd)](https://github.com/trevonerd) for [Trevisoft](https://trevisoft.dev). Original code is distributed under the [MIT License](LICENSE). Bundled libraries and model weights have their own [licenses and attribution](THIRD-PARTY.md).
