# Talking Forever 1.0.2 · CurseForge submission

Use `TalkingForever-1.0.2-addon.zip` for the CurseForge file. Setup offers the default 60 MB speech model as a download. Users of the portable ZIP get it when they first launch the companion. Both Windows packages include the runtime and third-party notices. The companion checks for newer setups at launch. Check the package hashes before submitting. [GitHub Releases](https://github.com/trevonerd/talking-forever/releases/latest)

| Field | Value |
| --- | --- |
| Name | Talking Forever |
| Game | World of Warcraft |
| Project type | Addons |
| Category | Chat & Communication |
| Flavor and supported version | Forever · 1.60.1 only |
| License | MIT |
| Summary | Dictate and translate WoW Forever chat on your Windows PC. |
| Description | [Copy the English project description](description.md) |
| Project avatar | [400 × 400 PNG](avatar.png) |
| File display name | Talking Forever 1.0.2 · Forever |
| File type | Release after the in-game check and distribution review |
| File changelog | [Copy the file changelog](file-changelog.md) |

## Gallery

| Image | Title | Caption |
| --- | --- | --- |
| [Dashboard](../companion.png) | Talking Forever for Windows | The companion starts with the microphone off. Test your input and see the default voice shortcuts. |
| [Microphone test](companion-microphone-test.jpg) | Transcript and translation | Try a phrase, review both texts, then end the test to return to the compact dashboard. |
| [Speech settings](companion-speech.jpg) | Microphone and translation | Choose an input, spoken language, translation target, and recognition model. Automatic sending is off by default. |
| [Shortcut settings](companion-controls.jpg) | Keyboard, mouse, and controller shortcuts | Assign separate controls for hold-to-talk, continuous listening, and cancellation. |

## Companion distribution

GitHub is the distribution page for the Windows companion. CurseForge's moderation policy prohibits external links that download files. Ask Author Support whether the GitHub project page can explain how to obtain the companion and which CurseForge field is appropriate. Check the destination as a signed-out visitor before submission. [GitHub project](https://github.com/trevonerd/talking-forever) · [Moderation policy](https://support.curseforge.com/support/solutions/articles/9000197279)

### Draft for Author Support

> We're preparing Talking Forever, an open-source addon for WoW: Forever 1.60.1. The CurseForge ZIP is a single addon folder containing Lua, XML, artwork and the MIT license. Voice dictation requires a separate Windows companion, available as setup or portable ZIP. It downloads selected speech and translation models once, then runs recognition and translation locally. It reads a small on-screen signal from the addon and uses the Windows clipboard shortcut to fill an open chat draft. Automatic sending is off by default. Can we link to a public project or documentation page that explains how to obtain the companion? Which location on the CurseForge project is appropriate?

## Submission order

1. Run the [live acceptance checks](../Validation.md#in-game-checklist), starting with a draft and manual confirmation. Review the interaction with Blizzard's addon policy and EULA before making any compatibility or approval claims. [Addon policy](https://eu.forums.blizzard.com/en/wow/t/wow-user-interface-add-on-development-policy/1642/1) · [Blizzard EULA](https://www.blizzard.com/en-us/legal/08b946df-660a-40e4-a072-1fbde65173b1/blizzard-end-user-license-agreement)
2. Publish the companion and a matching source snapshot with build instructions to the confirmed public destination. Keep the executable, runtime and notices together in the Windows ZIP. List the setup and ZIP checksums and explain the one-time model downloads in the release notes.
3. In the [Author Dashboard](https://authors.curseforge.com/#/projects/create/choose-game), create the World of Warcraft addon with the metadata above. Add the logo and gallery, then upload the addon ZIP as **Release** and select **Forever / 1.60.1**. [Submission guide](https://support.curseforge.com/support/solutions/articles/9000197241-creating-and-submitting-a-project)
4. After approval, check the signed-out project page and install it through CurseForge into the Forever profile. Verify the matching companion download and complete the first-draft setup on a clean Windows profile.
