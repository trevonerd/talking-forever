# Voice typing and translation for WoW Forever

Hold your talk key, speak and release it to fill a draft in native **World of Warcraft: Forever** chat. Keep the text in the language you spoke or translate it before it reaches chat. Review the draft and press **Enter** to send it.

**For WoW Forever 1.60.1. Requires the Talking Forever 1.0.2 Windows x64 companion.** If the companion isn't running when you log in, WoW opens a popup with a link you can copy. Type **`/tf setup`** to reopen it.

## What the addon adds

- A movable in-game microphone and a minimap button. The floating microphone hides when you open the world map. Open settings with **`/tf`** or a left-click on the minimap microphone.
- A destination menu. Right-click either microphone to choose where newly opened drafts go. For a whisper, open the intended recipient first.
- Optional WIM support for character whispers. Click the typing box for the intended recipient before dictating.
- Draft verification that lets the companion add phrases in order to the same native chat input.

## Set up your first draft

1. Install and enable **Talking Forever** for your Forever client. For a manual install, extract the addon ZIP into `_forever_/Interface/AddOns/` so `TalkingForever.toc` is inside the `TalkingForever` folder.
2. Run the Windows setup (about **68 MB**) or extract the full portable ZIP (about **81 MB**) outside AddOns and launch `TalkingForever.exe`. Setup offers the default **Balanced** speech model as a separate **60 MB** download. With the ZIP, the companion fetches it when you first open the app. Use **Test microphone** to check your transcript and any selected translation. The in-game microphones appear after WoW detects the running companion.
3. In WoW outside combat, hold **Mouse4**, speak a short phrase, and release. The companion opens or fills the native chat when the text is ready. Check the text and destination before pressing **Enter**.
4. For continuous listening, press **Ctrl+Space** or click the floating microphone. Pause briefly between phrases. **Ctrl+Shift+M** cancels the current phrase. Edit keyboard, mouse, and controller shortcuts in the companion.

## Optional translation

Under **Settings → Speech**, choose your spoken language and optional translation target. The dedicated English ↔ Italian models download about **238 MB per direction**. Many other pairs share one **1.26 GB** model. The companion only fetches the models you select and uses them offline once downloaded. The setup and companion interface are available in English and Italian.

## Audio and chat

Recognition and translation run on your PC. The companion uses the Windows clipboard to paste text into the active draft and reads a small on-screen signal from the addon to verify it. The companion starts with its microphone off. Automatic sending is available separately for single recordings and continuous listening. In continuous mode it sends each phrase as a separate message. Leave it off to add each phrase to one draft and send with Enter. Both options are off by default.

Report issues in the **Comments** tab. Include your game version, addon and companion versions, and the steps that reproduce the issue. Remove private chat text from screenshots and logs.

Created by Marco Trevisani (trevonerd) for Trevisoft. Original code is available under the MIT License.
