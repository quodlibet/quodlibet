---
name: release
description: Prepare a Quod Libet release - draft or update the NEWS.rst changelog, create a stable branch, set the version, and check release builds. Use when asked about a changelog, release notes, or releasing a version.
---

# Quod Libet release

`docs/development/maintainers.rst` ("Release Checklist") has the steps, and is the source of truth.
Read it first, and update it if a step has changed.
This skill covers what the checklist can't: writing the changelog, and what to check on the way.

Ask the maintainer before each of these, every time:
pushing to `main` or a `quodlibet-x.y` branch, merging PRs, pushing a `release-*` tag, publishing a release,
updating the website.
They also choose the release title. Until then, leave `TITLE GOES HERE`.

## Changelog

Work on a branch, and only add the new section: never edit the sections of past releases.

1. **List the changes** since the last release, `$LAST`:

   ```sh
   git log --no-merges --reverse --format='%h|%an|%s' release-$LAST..origin/main
   gh pr list --state merged --limit 500 --search "merged:>=YYYY-MM-DD base:main" \
     --json number,title,author,mergedAt
   ```

   Rebased PRs have no `(#123)` in their commits. Find those with
   `gh api repos/quodlibet/quodlibet/commits/SHA/pulls --jq '.[].number'`.
   Skip anything already listed for `$LAST`.

2. **Read the diff of anything user-visible.** Commit and PR titles are often misleading:
   "Fix all the Window titles" really fixed the headings of some message dialogs.
   Say what users will notice, and under which conditions (e.g. an option that's off by default).

3. **Drop what later changes overtook.** Check each entry is still true on `main`, and leave out:
   - changes that were reverted or replaced
   - fixes for bugs that were introduced after `$LAST`, as no release had them

4. **Leave out the noise:** dependency bumps, CI, tests, typing, logging and refactoring,
   unless packagers or contributors need to know. Those go in *Packaging Changes* or *Developer*.
   *Packaging Changes* is for dependencies, supported platforms and installed files, not build instructions.

5. **Write it up** like the latest section, with its `.. _release-x.y.z:` label, intro and compare link:
   - start with a few *Highlights*, chosen for the whole period and not just the latest work,
     with the most important first
   - then group by area, e.g. Playlists, Plugins, macOS. In each, list the oldest first, by merge date
   - one line per change, merging related PRs: `` * Fix the thing :pr:`123` (:user:`login`) ``
   - credit the PR's author, or whoever wrote the change if that was someone else

6. **Check it:** every PR number and credit matches GitHub, and `poetry install --with docs`
   then `poetry run sphinx-build -n docs /tmp/ql-docs` gives no new warnings.
   Then run `/code-review` on the diff, asking it to compare each entry with its PR.

## Before tagging

- The milestone has no open issues or PRs.
- The latest `release` workflow run built the source dist, Windows and macOS files.
  It runs daily on `main`; start it by hand for another branch.
  Only `release-*` tags create a (draft) release, so a manual run is a safe rehearsal.
- If the macOS job was "cancelled" with no steps, GitHub had no Mac free, so rerun it.
  Otherwise, read its log.
- People have tried those builds, on macOS and Windows too.

## Release notes

These go in the draft GitHub release, and are shorter than the changelog: the title, *Highlights* and a thank-you.
For the thank-you, suggest a few people by what users will notice, not just commit counts.
GitHub can list the first-time contributors (check it, as it can miss some):

```sh
gh api -X POST repos/quodlibet/quodlibet/releases/generate-notes \
  -f tag_name=release-x.y.z -f previous_tag_name=release-$LAST --jq .body
```

## After publishing

1. **Check the signatures:** `gpg --verify` each `.sig`, against the key in `docs/downloads.rst`.
2. **Update the docs.** They're built from `main`, so open a PR against it that:
   - copies the new `NEWS.rst` section and the `appdata.xml.in` release lines from the tag
   - adds the release to `dev-utils/release_db/make.py`, then runs it from that directory to update `docs/tables/`.
     Don't commit the `appcast/` directory it creates.
3. **Update the website's appcast** once those docs are live, as it links to them.
   `dev-utils/release_db/update.sh` pushes straight to the website.
4. **Draft the announcements** for the maintainer to post.
5. **List the issues the release fixes** that are still open, for the maintainer to close.
