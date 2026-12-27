# Publishing Talking Forever to CurseForge

[Publish addon to CurseForge](https://github.com/trevonerd/talking-forever/actions/workflows/curseforge.yml) submits the published GitHub addon ZIP to project 1841404 for WoW Forever 1.60.1. Windows builds stay on GitHub.

## One-time setup

Create an [author upload token](https://authors.curseforge.com/#/settings/api-tokens) and save it as the [repository secret CURSEFORGE_TOKEN](https://github.com/trevonerd/talking-forever/settings/secrets/actions/new). Never commit the token or put it in a workflow input.

## Release process

Publish a GitHub release with a matching version in the addon TOC and a `## X.Y.Z` section in CHANGELOG.md at the tag, including any prerelease suffix. Use English notes without external download links. Attach the addon ZIP, Windows setup and portable ZIP with the standard package filenames before publishing. The workflow adds a reminder about the matching Windows companion.

| GitHub tag example | GitHub prerelease | CurseForge type |
| --- | --- | --- |
| v1.0.11-alpha.1 | Yes | Alpha |
| v1.0.11-beta.1 | Yes | Beta |
| v1.0.11 | No, latest stable | Release |

Publishing from GitHub triggers the workflow. Pushing a tag alone does not. Releases created with GITHUB_TOKEN need an explicit handoff. Add this job after the job named `publish` in the build workflow, passing its published tag as an output. Use only in trusted release workflows.

```yaml
  curseforge:
    needs: publish
    permissions:
      contents: read
      statuses: write
    uses: trevonerd/talking-forever/.github/workflows/curseforge.yml@main
    with:
      tag: ${{ needs.publish.outputs.tag }}
      dry_run: false
    secrets:
      CURSEFORGE_TOKEN: ${{ secrets.CURSEFORGE_TOKEN }}
```

## Manual verification and recovery

Select **Run workflow** on main and enter the published tag. Leave **Validate without uploading** checked to validate, or uncheck it to submit an existing release. Changes to the publisher on main run a dry check against v1.0.11-alpha.1. Dry runs can validate GitHub assets without the secret. When configured, they also query the WoW game versions.

The workflow checks the GitHub SHA-256 digest and archive contents. A successful submission records the CurseForge file ID in the commit status for that tag. It still needs CurseForge moderation. A rerun skips recorded successes. Never resubmit a file already uploaded manually. Versions through 1.0.10 are excluded.

After an explicit rejection fix the cause and retry. A timeout can leave a pending status. Check the [author dashboard](https://authors.curseforge.com/) first. If the file exists, record a success with its file ID. Only if the file is confirmed absent record a failure and retry. Use the same tagged commit SHA and status context. For example, with TAG, SHA, STATE and DESCRIPTION set in a maintainer shell, run

```sh
gh api "repos/trevonerd/talking-forever/statuses/$SHA" -f context="curseforge/$TAG" -f state="$STATE" -f description="$DESCRIPTION"
```

Run the offline checks with `python3 -m unittest discover -s tests -p test_curseforge.py -v`.
