# Voice typing and translation for WoW Forever

Hold your talk key, speak and release it to fill a draft in native **World of Warcraft: Forever** chat. Keep the text in the language you spoke or translate it before it reaches chat. Review the draft and press **Enter** to send it.

**For WoW Forever 1.60.1. Requires the separate Talking Forever 1.0.0 Windows x64 companion.**

## What the addon adds

- A movable in-game microphone and a minimap button. Open settings with **`/tf`** or a left-click on the minimap microphone.
- A destination menu. Right-click either microphone to choose where newly opened drafts go. For a whisper, open the intended recipient first.
- Draft verification that lets the companion add phrases in order to the same native chat input.

## Set up your first draft

1. Install and enable **Talking Forever** for your Forever client. For a manual install, extract the addon ZIP into `_forever_/Interface/AddOns/` so `TalkingForever.toc` is inside the `TalkingForever` folder.
2. Type **`/tf setup`** in WoW for the companion download address. Extract the matching Windows companion ZIP to its own folder. Keep `TalkingForever.exe`, `_internal`, and `models` together. Launch the EXE and use **Test microphone** to see a transcript and, when enabled, a translation in the companion. When you return to WoW, the addon reveals the two microphones after it detects the running companion.
3. In WoW outside combat, hold **Mouse4**, speak a short phrase, and release. The companion opens or fills the native chat when the text is ready. Check the text and destination before pressing **Enter**.
4. For continuous listening, press **Ctrl+Space** or click the floating microphone. Pause briefly between phrases. **Ctrl+Shift+M** cancels the current phrase. Edit keyboard, mouse, and controller shortcuts in the companion.

## Optional translation

Under **Settings → Speech**, choose the language you speak and the language you want to appear in chat. You can also leave translation off for dictation in the original language. Dedicated English ↔ Italian translation is included. Other pairs may require a one-time 1.26 GB download, after which translation runs on your PC. The companion interface is available in English and Italian.

## Audio and chat

Recognition and translation run on your PC. The companion uses the Windows clipboard to paste text into the active draft and reads a small on-screen signal from the addon to verify it. The companion starts with its microphone off. Automatic sending is available separately for single recordings and continuous listening. In continuous mode it sends each phrase as a separate message. Leave it off to add each phrase to one draft and send with Enter. Both options are off by default.

Report issues in the **Comments** tab. Include your game version, addon and companion versions, and the steps that reproduce the issue. Remove private chat text from screenshots and logs.

Created by Marco Trevisani (trevonerd) for Trevisoft. Original code is available under the MIT License.
