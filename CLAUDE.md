# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

The scaffold (build step 1 in `plan.md`) is in place, but the scanner, store and UI are placeholders. Read `plan.md` before starting work, and treat its decisions as settled unless the user says otherwise.

## Commands

- `uv sync`: install Python deps and build the Rust extension (`peakybinder._scanner`) in editable mode. Re-run after changing Rust code.
- `uv run pytest`: run Python tests. Run one with `uv run pytest tests/test_api.py::test_health`.
- `uv run ruff format . && uv run ruff check --fix .`: format and lint.
- `uv run peakybinder serve`: run the API, plus the built UI if `web/dist` exists.
- `cd web && npm install && npm run build`: build the frontend to `web/dist`. `npm run dev` starts Vite, which proxies `/api` to port 8000.
- `cargo` commands run inside `scanner/`.

## Conventions

All Python changes must be formatted with ruff (`uv run ruff format .` and `uv run ruff check --fix .`). See `CONTRIBUTING.md`.

## What it is

peakybinder is a disk-usage visualiser: a Grafana-style web page with one tab per configured storage device, showing the biggest areas, folders and files. It supports drill-down and browsing back through time using saved snapshots. macOS is the primary target, but the design stays OS-agnostic. NAS and network mounts are supported and treated as slow.

## Planned architecture

Four layers (details in `plan.md`):

- **Rust scanner** (`scanner/`, exposed to Python via PyO3 and built with maturin). A parallel directory walk that emits per-directory records (mtime, direct bytes, file and dir counts). It emits per-file records only for files above a size threshold (default 10 MB).
- **Python package** (`src/peakybinder/`, managed with uv).
  - `config.py`: TOML device config.
  - `store.py`: DuckDB schema, snapshot writes and aggregate queries.
  - `scan.py`: orchestrates the scanner and store, and tracks job progress.
  - `api.py`: FastAPI REST app that also serves the built frontend.
- **DuckDB state**: a single file, `peaky.duckdb`. Tables are `devices`, `snapshots`, `dirs` and `big_files`.
- **Frontend** (`web/`): React, Vite and ECharts. It builds to `web/dist`, which FastAPI serves statically.

## Design constraints that span files

- **Snapshots are stored whole.** Unchanged directories are copied forward from the previous snapshot, so time travel is a plain `WHERE snapshot_id = ?`. Rolled-up totals (`total_bytes`, `total_files`) are computed at scan end, not at query time.
- **Incremental scans prune by directory mtime.** The scanner receives the previous snapshot's `dir -> mtime` map and skips `readdir` for unchanged directories. It must still descend into subdirectories, because a parent's mtime does not reflect changes below it.
- **In-place file growth is invisible to mtime pruning.** Mitigations: a periodic full rescan (default weekly), a `--deep` flag, and always re-stat files already above the large-file threshold. Tests must treat this as a documented exception when asserting that an incremental scan equals a full scan.
- **Sizing rules.**
  - Use allocated size (`st_blocks*512`) as the primary size.
  - Dedupe hardlinks by (dev, inode).
  - Do not cross mount points or follow symlinks.
  - On macOS, skip firmlink and system-volume duplicates (`/System/Volumes/Data`) so nothing is double-counted.
- **Network mounts**: lower concurrency, longer timeouts, and no per-file stat when the directory is unchanged.
- **API.** REST only; GraphQL is deferred. The main endpoints are `/devices`, `/devices/{id}/scan`, `/scans/{job}`, `/snapshots/{sid}/tree`, `/snapshots/{sid}/top`, `/devices/{id}/history` and `/snapshots/{a}/diff/{b}`.

## Verification targets (from the plan)

- Compare totals against `du -sk` on a real macOS home directory.
- An incremental scan must equal a full scan after add, remove and rename mutations.
- The end-to-end flow is `uv run peakybinder serve`, then add a device, scan, drill in, create a file, rescan, diff, and scrub back to the earlier snapshot.
