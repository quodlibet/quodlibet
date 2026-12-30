AGENTS.md
=========

Guidance for AI coding agents (Claude Code, Codex, Copilot, Cursor and others)
working on Quod Libet, and for the people driving them.
Human contributors should find it useful too:
it collects the review comments maintainers otherwise repeat on most PRs.


Policy on AI-assisted contributions
-----------------------------------

AI tools are welcome here, but a person is always responsible for what they submit.

- **You own the change.** Read every line before opening a PR.
  You should be able to explain why each change is there, and answer review questions yourself.
- **Attribute it, every time.** Disclose any AI help with the code, tests or description,
  however small:
  - end each commit an AI tool helped write with a `Co-authored-by:` trailer
    naming the tool and model, e.g. `Co-authored-by: Claude Opus 5.6 <noreply@anthropic.com>`;
  - end the PR description with a line naming the tools.
    The footer some tools add themselves is enough.

  **Agents: do this yourselves, without being asked,
  and never remove or reword an existing attribution.**
  PRs with undisclosed AI-written content may be closed.
- **Run it.** Run the tests and linters below before asking for review.
  For UI changes, also run Quod Libet and check the change works.
- **Review before you ask for review.** Run Claude Code's `/code-review` (or your tool's equivalent)
  over the diff, and check the PR is:
  - **minimal**: nothing the change doesn't need.
    No drive-by refactors, reformatting or "while I was here" changes:
    they bury the real change and make review slower;
  - **atomic**: one logical change per commit, and one issue per PR.
    If it starts to grow, take out any refactors and clean-ups the change doesn't need.
    They're welcome as separate small PRs, but only if neither PR depends on the other;
  - **easy to follow**: a human reviewer should understand it in one read.
- **No unattended agents.** Agents must not open issues, PRs or comments on their own,
  nor reply to reviewers on someone's behalf.
- **Keep descriptions short.** Say what changed and why, in a few sentences.
  Skip summaries of the diff, test counts and marketing language.

PRs that ignore this may be closed without a detailed review.


Project overview
----------------

Quod Libet is a GTK music player and library manager written in Python.
Ex Falso (tag editor) and Operon (CLI) share the same code base.

- `quodlibet/qltk/`: GTK widgets and windows
- `quodlibet/browsers/`: Library browsers (Search, Albums, Playlists, …)
- `quodlibet/ext/`: Plugins, grouped by type
- `quodlibet/formats/`: Audio file format support (via Mutagen)
- `quodlibet/library/`: Library management
- `quodlibet/util/`: General utilities
- `tests/`: pytest suite; `tests/plugin/` for plugins
- `po/`: Translations (managed on Weblate)
- `docs/`: Sphinx user and developer docs (reStructuredText)

See `docs/development/` for the full developer guide.


Setup and commands
------------------

Python 3.10+, with dependencies managed by Poetry.
A Nix flake provides Python, Poetry and the GTK/GStreamer libraries;
see `docs/development/devenv.rst` for other platforms.
With Nix, run each command below as `nix develop -c -- <command>`,
and before the first install point Poetry at the flake's Python with `poetry env use python3.12`.
If the venv breaks (for example GLIBC errors after a flake update),
delete `.venv` and repeat those two steps.

```sh
poetry install -E plugins              # dev dependencies and plugin extras
poetry run ruff format quodlibet tests # format
poetry run ruff check quodlibet tests  # lint
poetry run mypy quodlibet tests        # type check
poetry run pytest tests/ -x            # full suite (includes the quality checks above)
poetry run pytest tests/test_formats_mp3.py  # a single file
```

CI runs the same suite on Linux, Windows (MSYS2), macOS and Flatpak.


Code conventions
----------------

- Make the smallest change that does the job, and match the surrounding code's style and idioms.
  Quod Libet has many rarely used UI paths, so rewriting working code costs more than it seems.
- Format and lint with Ruff; the config is in `pyproject.toml`.
- Put imports at the top of the file.
  Only import inside a function to break a real circular import.
- Add type annotations to new and changed code.
- Use f-strings in new code.
- Prefer `pathlib.Path` to `os.path` in new code.
- Make boolean parameters keyword-only (`def f(song, *, force=False)`).
- Write all comments and identifiers in English.
- Keep comments short, ideally one line, and say what the code does now and why,
  not how it got there.
  Give new functions a docstring when the name isn't enough.
- Never use `print()`: use `print_d` (debug), `print_w` (warning) or `print_e` (error)
  from `quodlibet`.
- Every new Python file starts with a licence header, usually
  `# SPDX-License-Identifier: GPL-2.0-or-later` (checked by `tests/quality`).
- Don't raise a dependency's minimum version in `pyproject.toml` unless the code needs it.
- Pin GitHub Actions to a full commit SHA, with the version in a comment.


User-visible text
-----------------

- Mark all user-visible strings as translatable with `_()`, or `ngettext()` for plurals.
  Add a `# Translators:` comment when the context is ambiguous.
- If a file gains its first translatable string, add it to `po/POTFILES.in`
  (`tests/test_po.py` fails otherwise).
- Escape values interpolated into Pango markup with `quodlibet.util.escape`.
- Never edit `po/*.po` files by hand: translations come from Weblate.
- New config options need a comment in `quodlibet/config.py` explaining them.
  Niche options belong in the Advanced Preferences plugin, not the main Preferences window.
- Document user-facing features in `docs/guide/`.


Tests
-----

- Add tests for new features and bug fixes.
  A bug fix should include a test that fails without it.
- Write new tests as plain functions with pytest fixtures (e.g. `tmp_path`), not test classes.
- Use bare `assert` in new tests, never `self.assertEqual` and friends,
  even inside existing `TestCase` classes.
- Keep tests concise, and test one behaviour per test.
  Name it descriptively (`test_blank_tags_are_skipped`, not `test_everything`)
  rather than adding a docstring.
- Set any config a test depends on in the test, and assert on concrete expected values.
- Reuse existing fixtures and helpers in `tests/helper.py` before writing new ones;
  don't over-mock.
- Keep assertions in the tests, not in helpers.
  Give a helper a short docstring only where good naming isn't enough.
- Add an assertion message only where the failure would be hard to understand without one.
- Don't sleep for a fixed time: use `wait_until()` from `tests/helper.py`.
- Don't loosen existing assertions or tolerances to make a test pass
  without explaining why in the PR.


Docs and prose
--------------

Use [Semantic Line Breaks](https://sembr.org) in reStructuredText, Markdown,
docstrings and comments: start each sentence on a new line, which keeps diffs readable.
Within a long sentence, break at a clause boundary only when needed to fit the line width.


Pull requests
-------------

- Link the issue the PR addresses, and fill in the PR template,
  including the AI attribution described above.
- Make commits atomic: one logical change each.
  Use a short imperative subject, and add a line or two of body only when the *why* isn't obvious.
- To update a PR, merge `main` into the branch.
  Don't force-push once review has started.
- If CI fails, fix it before asking for review.
