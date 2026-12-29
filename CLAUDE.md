@AGENTS.md


GTK4 migration (this branch)
----------------------------

- **Write idiomatic GTK4 code.**
  Never add shims, monkey-patches or wrappers that make GTK4 look like GTK3,
  and never write code meant to work on both.
  If a shim already exists in `quodlibet/_init.py`, update its callers to the native API, don't extend it.
- See `GTK4_MIGRATION_STATUS.md` for the current state, known test failures and remaining shims.
- Mark incomplete migrations with `# TODO GTK4:`, and otherwise avoid comments about the migration.
- `quodlibet.qltk.get_children()` iterates over a GTK4 widget's children.
- Use the `/gtk4` skill for migration guidance.
- Official guide: https://docs.gtk.org/gtk4/migrating-3to4.html
