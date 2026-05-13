# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] — 2026-05-12

### Added

- Initial release, extracted from `agent-harness-card-extractor/card_extractor/review.py`.
- `ReviewQueue` — file-backed queue with `pending/` and `reviewed/` subdirectories.
- `ReviewItem` — Pydantic model for a queued item: `timestamp`, `source_ref`, `extraction` (dict), `validation` (dict), `context` (str), `extras` (dict).
- Methods: `flag_for_review()`, `list_pending()`, `read_pending()`, `mark_reviewed()`.

### Genericized from source

- Hardcoded `CardExtraction` extraction model replaced with arbitrary Pydantic `BaseModel` — stored as `dict` via `model_dump()`.
- Hardcoded `crop_path`, `page`, `box_index` fields replaced with an open `**extras` kwarg dict.
- Hardcoded `ValidationResult` replaced with a plain `dict` to keep the package dependency-light (only `pydantic`).
- `wiki_context: str` renamed to generic `context: str`.

### Renamed / restructured vs. source

- Source used a single flat `queue_dir` with `<uuid>.json` files and a `status` field on each item to distinguish pending / corrected / approved. This release uses two directories (`pending/` and `reviewed/`) and `<int_ms_timestamp>_<safe_source_ref>.json` filenames so listing pending items is a simple glob with no per-file parsing.
- Source `submit_review(item_id, status, correction=...)` is collapsed into `mark_reviewed(path, corrected=...)` — moves the file from `pending/` to `reviewed/` and optionally rewrites the extraction with the corrected version.
- Source `list_pending()` returned parsed `ReviewItem` objects; this release returns `list[Path]` and adds `read_pending(path)` for lazy parsing. This avoids paying parse cost when callers only need to count or iterate filenames.
- Source `list_all()` and `get(item_id)` are not ported — callers can `glob` the two directories directly. Re-add if a downstream caller needs them.
- Source `compile_reviewed_to_wiki()` was card-extractor–specific (knew about `INSURANCE` vs `GOVERNMENT` card fields and called `CardKnowledgeWiki.compile_correction`). Not ported — that integration logic belongs in the harness, not in this generic tool.

### Not yet supported

- No CLI (yet) — Python API only.
- No async API.
- No locking — concurrent writers may race on filenames if they call `flag_for_review` in the same millisecond. Add a uuid suffix if you hit this in practice.
