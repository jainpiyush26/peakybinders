# Contributing to peakybinder

Read `plan.md` first. It holds the design and the build order, and its decisions are settled unless the maintainers say otherwise.

## Formatting and linting

All Python changes must be formatted with [ruff](https://docs.astral.sh/ruff/). Run both commands before every commit:

```
uv run ruff format .
uv run ruff check --fix .
```

- A change is not ready if `ruff format --check .` or `ruff check .` reports anything.
- Keep formatting changes in the files you are already touching. Do not reformat unrelated files in the same commit.
- Ruff settings live in `pyproject.toml`. Change them only in a dedicated commit.

## Workflow

- Work on `main` and push to `origin/main` by default. Use a separate branch only when a maintainer has created one for the change.
- Keep each commit and pull request focused on one change.
- Write commit messages in the imperative mood, for example "Add hardlink dedupe to scanner".
- If you are working on a maintainer-created branch, open a pull request against `main` and describe what changed and why.

## Tests

- Add or update tests with every behaviour change.
- Incremental-scan tests must compare against a full scan. The one documented exception is in-place file growth, which mtime pruning cannot see (see `plan.md`).
