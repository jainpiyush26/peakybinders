# peakybinder: disk usage visualiser

## Context
Build a tool that shows what is on your storage devices as a Grafana-style web page. It has one tab per configured device, macro-level views first (biggest areas, folders and files), drill-down, and browsing back through time using saved scan state. macOS is the primary target, but the design stays OS-agnostic. NAS and network mounts are supported but treated as slow. The repo is empty apart from `.gitignore`.

Decisions made: Rust scanner, Python (FastAPI) API, DuckDB state, React + Vite + ECharts frontend, incremental scans via directory-mtime pruning with a full-rescan fallback.

## Architecture
```
peakybinder/
  pyproject.toml            # uv-managed; maturin build for the Rust ext
  scanner/                  # Rust crate, exposed to Python via PyO3 (maturin)
    src/lib.rs              # scan(root, prev_state, opts) -> stream of dir records
  src/peakybinder/
    config.py               # devices config (TOML): name, path, type(local|network), excludes
    store.py                # DuckDB schema, snapshot writes, aggregate queries
    scan.py                 # orchestrates scanner + store, scan jobs/progress
    api.py                  # FastAPI app (REST), serves built frontend
  web/                      # React + Vite + ECharts
  tests/
```

### Scanner (Rust)
- Parallel directory walk (`jwalk`/`ignore`-style work-stealing, or custom rayon walker). On macOS use `getattrlistbulk` for one-syscall-per-directory metadata. Fall back to `readdir`+`lstat` elsewhere (Linux `statx`, Windows `FindFirstFileEx`).
- Record per directory: path, mtime, direct file bytes (allocated and logical), file count, dir count. Per file only for files above a size threshold (default 10 MB, configurable), to keep state small while still answering "biggest files".
- Use allocated size (`st_blocks*512`) as the primary size. Dedupe hardlinks by (dev, inode). Do not cross mount points or follow symlinks. Skip firmlink and system volume duplicates on macOS (`/System/Volumes/Data`).
- Incremental: the scanner takes the previous snapshot's `dir -> mtime` map. If a directory's mtime is unchanged, it skips `readdir` and reuses the previous direct-children records. Subdirectories are still visited, because a parent's mtime does not reflect changes below it.
- Network mounts: lower concurrency, longer timeouts, and no per-file stat when the directory is unchanged.
- Known limit: a directory's mtime changes on add, remove or rename, but not when an existing file's contents grow. Pruning will therefore miss in-place size changes (VM images, databases, logs). Mitigations: a periodic full rescan (configurable, default weekly), a `--deep` flag, and always re-stat files already above the large-file threshold.
- An optional later fast path uses macOS FSEvents (persisted event IDs) to learn exactly which directories changed.

### State (DuckDB, single file `peaky.duckdb`)
- `devices(id, name, path, kind)`
- `snapshots(id, device_id, started_at, finished_at, mode[full|incremental], total_bytes, file_count, errors)`
- `dirs(snapshot_id, path, parent_path, depth, own_bytes, own_files, total_bytes, total_files, mtime)`. Rolled-up totals are computed at scan end.
- `big_files(snapshot_id, path, parent_path, size_bytes, mtime, ext)`
- Snapshots are stored whole, and unchanged dirs are copied forward from the previous snapshot. This makes time-travel a simple `WHERE snapshot_id = ?`. Add a retention policy (e.g. keep daily for 30 days, weekly after that).
- Optional later: a `by_extension` rollup table for a file-type breakdown.

### API (FastAPI, REST)
- `GET/POST /devices`, `DELETE /devices/{id}`
- `POST /devices/{id}/scan?mode=incremental|full`, `GET /scans/{job}` (progress, via polling or SSE)
- `GET /devices/{id}/snapshots`
- `GET /snapshots/{sid}/tree?path=&depth=1`: children with sizes, for treemap and drill-down
- `GET /snapshots/{sid}/top?kind=files|dirs&limit=`
- `GET /devices/{id}/history?path=`: size over time for a path
- `GET /snapshots/{a}/diff/{b}?path=`: growth and shrinkage between snapshots
- GraphQL is deferred. The REST shape maps onto it later if wanted.

### Frontend (React + Vite + ECharts)
- A tab per device. A Grafana-style panel grid: total used (stat), treemap, top-N folders (bar), top-N files (table), size-over-time (line), and growth since a chosen snapshot.
- Global time picker and snapshot scrubber that re-queries every panel. Clicking a treemap cell or table row drills down, with a breadcrumb for navigating back up.
- Built to `web/dist` and served by FastAPI as static files.

## Build order
1. Project scaffold: uv, maturin, Rust crate, FastAPI app, Vite app.
2. Rust scanner: full scan with directory aggregation, benchmarked on a large local directory.
3. DuckDB store with snapshot writes and the aggregate queries.
4. Incremental scan using mtime pruning, with tests covering add, remove, rename and in-place growth.
5. REST API and scan job runner.
6. Frontend: device tabs, treemap and top-N panels, then the time scrubber, diff and history.
7. Network-mount tuning, retention and scheduled scans.

## Verification
- Rust unit tests on a temp tree: sizes, hardlink dedupe, symlink handling, mount-boundary skip.
- Python tests: store roll-ups match a reference `du`, an incremental scan equals a full scan after mutations (except documented in-place growth), and API responses are checked against fixtures.
- Benchmark on a real macOS home directory: compare against `du -sk` for totals, and time a full scan against an incremental one with no changes.
- End-to-end: `uv run peakybinder serve`, add a device, trigger scan, open the page, drill into the treemap, create a file, rescan and see it in the diff, then scrub back to the earlier snapshot.
- macOS specifics: check permissions (Full Disk Access prompt), APFS clones and sparse files, and that the system and data volume is not double-counted.
