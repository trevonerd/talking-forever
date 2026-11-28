<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/wordmark-dark.svg">
  <img src="docs/wordmark.svg" width="540" alt="Talking Forever">
</picture>

# Voice typing and translation for WoW Forever

Talking Forever lets you dictate into the native **World of Warcraft: Forever** chat. Hold your talk shortcut, speak and release it to fill a chat draft. Keep the original language or choose a translation target. The Windows companion processes audio on your PC.

**[GitHub Releases](https://github.com/trevonerd/talking-forever/releases)** · [User guide](docs/UserGuide.md) · [Build from source](docs/Development.md) · [Changelog](CHANGELOG.md)

![Talking Forever desktop companion with microphone controls and the English interface](docs/companion.png)

## Install

This guide covers the matching **Talking Forever 1.0.0 addon and Windows companion**. Talking Forever targets **World of Warcraft: Forever 1.60.1** on Windows x64, build **1.60.1.71139**, product `wowf`, interface `16001`.

1. Open the [1.0.0 release](https://github.com/trevonerd/talking-forever/releases/tag/v1.0.0) and download **Source code (zip)**. Copy the `TalkingForever` addon folder from the archive into `_forever_/Interface/AddOns/`. The final path must be `TalkingForever/TalkingForever.toc` directly under `AddOns`.
2. Download `TalkingForever-1.0.0-windows-x64.zip` from the same release and extract it to its own folder outside the game directory. Keep the full folder together and launch `TalkingForever.exe`. The portable download includes Balanced and Quality recognition and dedicated English ↔ Italian translation. Other translation pairs may require a one-time 1.26 GB model download.
3. Enable **Talking Forever** in the WoW AddOns list. With the companion running, bring WoW to the foreground and wait for the in-game confirmation. Type **`/tf setup`** to see the companion download address again. Start dictation outside combat. A short pause ends a phrase in continuous mode. You can continue speaking during translation.
4. With automatic sending off, review the draft and press **Enter**. When automatic sending is on in continuous mode, each phrase is sent as its own message. Left-click the minimap microphone for addon settings. The floating microphone is part of the WoW interface and starts listening on left-click. Right-click either microphone to choose the automatic chat destination.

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

Created by [Marco Trevisani](https://www.marcotrevisani.com) [(trevonerd)](https://github.com/trevonerd) for [Trevisoft](https://trevisoft.dev). Original code is distributed under the [MIT License](LICENSE). Bundled libraries and model weights have their own [licenses and attribution](THIRD-PARTY.md).
