# AGENTS.md

## Overview

`marshmallow-peewee` wires the Peewee ORM into Marshmallow 4. Flat layout, no `src/`.

- `marshmallow_peewee/` (~450 lines): `schema.py` (`ModelSchema`, `SchemaOpts`,
  `SchemaMeta`; Meta options `model`, `model_converter`, `dump_only_pk`,
  `string_keys`, `id_keys`), `convert.py` (`DefaultConverter`), `fields.py`
  (`Related`, `ForeignKey`, `FKNested`), `config.py` (`DEFAULTS`, `setup()`),
  `types.py`. `py.typed` marks it typed.
- `tests/` — pytest package importing `.models` (`Role`, `User`,
  `SubclassedCharField` on a `peewee.Proxy`); `conftest.py` has an in-memory
  SQLite `db` fixture plus autouse table creation.
- `README.md` — user docs; every sample must work.
- `pyproject.toml` — deps, ruff, pyrefly, pytest, bump-my-version, version.
- `Makefile` — dev entry points.
- `Changelog` — stale since 2023; releases rely on conventional commits.

Tooling: `uv`, ruff, pyrefly, pre-commit. Python `>=3.11`, CI matrix 3.11–3.15.
Working branch `develop`, `master` for releases.

## High-risk commands

- `make release|minor|patch|major` — bumps the version, commits, tags, merges and
  **pushes to origin with tags**. Never run without an explicit request.
- `git push`, `git tag`, `uv publish`, `gh release` — publishing is triggered by
  pushes to `master`. Do not run.
- `uv lock` / `uv sync` — rewrites `uv.lock` (pre-commit verifies it with
  `uv-lock --check`). Only on real dependency changes.
- `make clean` — deletes `build/`, `dist/`, `*.egg-info`, `__pycache__`. `dist/`
  holds release artifacts; prefer targeted `rm`.

## Validation

Run from the repo root; all use the local `.venv` via `uv`:

```sh
uv run pytest -q tests        # full suite, ~50ms
uv run pytest -q tests/test_schema.py -k name   # focused run
uv run ruff check             # lint
uv run ruff format --check    # `uv run ruff format` to fix
uv run pyrefly check          # package only; keep it fully annotated
make lint                     # pyrefly + ruff
```

Tests use in-memory SQLite: fast, no network, no fixtures on disk.

## Editing guidelines

- Style: `from __future__ import annotations`, two blank lines between top-level
  defs, `X | None`, `# noqa` only for genuine ruff conflicts (`TRY003`,
  `EM101`).
- Ruff: `select = ["ALL"]`, `line-length = 100`; a new violation fails CI. Do
  not edit the ignore list to dodge a real issue.
- New behavior needs a test in the matching `tests/test_*.py`; test models go in
  `tests/models.py` behind the shared `proxy`.
- Public API changes update `__all__` in `marshmallow_peewee/__init__.py` and
  the README examples.
- Never hand-edit `version` in `pyproject.toml`; use bump-my-version.
- Conventional Commits, enforced by a commit-msg hook. Do not commit or push
  unless explicitly instructed.

## Avoid

- Generated and git-ignored: `.venv/`, `.tox/`, `build/`, `dist/`,
  `*.egg-info/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`,
  `.ruff_cache/`, `.coverage`.
- `uv.lock` — regenerate only with `uv lock` for real dependency changes.
- `.git` is a gitdir pointer file (`../.git/modules/marshmallow-peewee`), not a
  directory — do not "fix" or delete it.
- `pyproject.toml` tool sections feed pre-commit, CI and packaging; change them
  deliberately.
- `todo.txt` — git-ignored scratch notes.

## Notes

- Layout is deliberately flat (`module-root = ""`, `module-name =
  "marshmallow_peewee"`); moving the package into `src/` breaks the build.
- `setup()` mutates process state (`config.DEFAULTS`); `tests/test_config.py`
  snapshots and restores it in an autouse fixture — do the same.
- `Related` builds a nested `ModelSchema` at bind time; changes affect both
  `ForeignKey` and `FKNested`.
- Pre-commit stages: `commit-msg` (conventional commits), `pre-commit` (ruff
  format/check, pyrefly, uv-lock check, file hygiene), `pre-push` (`pytest`).
- CI `.github/workflows/tests.yml`: pyrefly, ruff and pytest on 3.11–3.15 for
  `master`/`develop`; `publish.yml` publishes to PyPI after a green `master`
  build.

## Defaults for agents

- Read `schema.py` and `convert.py` before changing field behavior.
- Keep `README.md` in sync; `make release`/`git push` are off limits without an
  explicit request. No secrets or database files are needed; do not create them.
