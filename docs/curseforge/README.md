# Talking Forever 1.0.10 · CurseForge submission

See [GitHub Actions publishing](automation.md) for all releases after 1.0.10. The following instructions describe the historical manual submission.

Use `TalkingForever-1.0.10-addon.zip` for the CurseForge file. It works with the 1.0.10 Windows companion. Setup offers the default 60 MB speech model as a download. Users of the portable ZIP get it when they first launch the companion. Both Windows packages include the runtime and third-party notices. The companion checks for newer setups at launch. [Companion downloads](https://github.com/trevonerd/talking-forever/releases)

| Field | Value |
| --- | --- |
| Name | Talking Forever |
| Game | World of Warcraft |
| Project type | Addons |
| Category | Chat & Communication |
| Flavor and supported version | Forever · 1.60.1 only |
| License | MIT |
| Summary | Speak to type in WoW Forever chat. Translate before you send. |
| Description | [Copy the English project description](description.md) |
| Project avatar | [400 × 400 PNG](avatar.png) |
| File display name | Talking Forever 1.0.10 · Forever |
| File type | Release after the in-game check and distribution review |
| File changelog | [Copy the file changelog](file-changelog.md) |

## Gallery

| Image | Title | Caption |
| --- | --- | --- |
| [Microphone and chat](../wow/wow-mic-and-chat.png) | Microphone and chat draft | A draft at Sun Rock Retreat with the floating microphone above the player frame. |
| [Destination menu](../wow/wow-chat-destination.png) | Pick your chat channel | Right-click the in-game microphone to choose where the next draft goes. |
| [Controller macros](../wow/wow-controller-macros.jpg) | Voice controls on the Gamepad bar | Assign TF P and TF C to the slots you use in WoW. |
| [Addon options](../wow/wow-addon-options.jpg) | Talking Forever addon options | Type `/tf` to set the chat destination, show or hide the microphone buttons, and test a WoW shortcut. |
| [Dashboard](../companion.png) | Talking Forever for Windows | The companion starts with the microphone off. Test your input and check your assigned shortcuts. |
| [Microphone test](companion-microphone-test.jpg) | Transcript and translation | Try a phrase, review both texts, then end the test to return to the compact dashboard. |
| [Speech settings](companion-speech.jpg) | Microphone and translation | Choose an input, spoken language, translation target, and recognition model. Automatic sending is off by default. |
| [First launch](first-run.png) | Choose your voice controls | Pick how to talk and assign a separate cancel button. |
| [Shortcut settings](companion-controls.jpg) | Keyboard, mouse, and controller shortcuts | Assign separate controls for hold-to-talk, continuous listening, and cancellation. |

## Companion distribution

The CurseForge description explains that dictation requires the Windows companion. The in-game setup popup shows the Releases address when a player uses the setup command. Players can reopen the popup with `/tf setup`. CurseForge's moderation policy prohibits external file download links and does not explicitly address this in-game setup flow. [GitHub project](https://github.com/trevonerd/talking-forever) · [Moderation policy](https://support.curseforge.com/support/solutions/articles/9000197279)

### Draft for Author Support

> We're preparing Talking Forever, an open-source addon for WoW: Forever 1.60.1. The CurseForge ZIP is a single addon folder containing Lua, XML, artwork and the MIT license. Voice dictation requires a separate Windows companion, available as setup or portable ZIP. It downloads selected speech and translation models once, then runs recognition and translation locally. It reads a small on-screen signal from the addon and uses the Windows clipboard shortcut to fill an open chat draft. Optional automatic sending uses a keypress and is off by default. The CurseForge description states the requirement. The in-game setup popup, which players can reopen with `/tf setup`, shows the GitHub Releases address. Is this setup flow eligible for listing?

## Submission order

1. Run the [live acceptance checks](../Validation.md#in-game-checklist), starting with a draft and manual confirmation. Review the interaction with Blizzard's addon policy and EULA before making any compatibility or approval claims. [Addon policy](https://eu.forums.blizzard.com/en/wow/t/wow-user-interface-add-on-development-policy/1642/1) · [Blizzard EULA](https://www.blizzard.com/en-us/legal/08b946df-660a-40e4-a072-1fbde65173b1/blizzard-end-user-license-agreement)
2. Check that the 1.0.10 companion setup and portable ZIP are available from the public release page. Explain the one-time model downloads in the description.
3. In the [Author Dashboard](https://authors.curseforge.com/), open the existing Talking Forever project and upload the addon ZIP as **Release**. Select **Forever / 1.60.1**. [File upload guide](https://support.curseforge.com/support/solutions/articles/9000197242-file-types-and-additional-fields)
4. After approval, check the signed-out project page and install the addon through CurseForge into the Forever profile. Verify the companion download and complete the first-draft setup on a clean Windows profile.
