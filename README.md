# agent-tool-review-queue

Human-in-loop review queue: route low-confidence agent outputs to a queue directory, surface human corrections back to the pipeline.

Extracted from [`agent-harness-card-extractor`](https://github.com/PatientVibes/agent-harness-card-extractor) and genericized — the queue accepts any Pydantic `BaseModel` extraction, with arbitrary per-item metadata via `**extras`.

## Install

```bash
uv tool install --editable D:/agent-tool-review-queue
# or, as a library dependency:
uv pip install -e D:/agent-tool-review-queue
```

## Use

```python
from pathlib import Path
from pydantic import BaseModel
from review_queue import ReviewQueue


class MyExtraction(BaseModel):
    name: str
    confidence: float


queue = ReviewQueue(Path("./review_queue"))

# Flag a low-confidence extraction
path = queue.flag_for_review(
    source_ref="invoice_2026_05_12.pdf",
    extraction=MyExtraction(name="Acme Co.", confidence=0.42),
    validation={"valid": False, "issues": ["confidence below 0.7"]},
    context="page 3, box 2",
    # Anything else you want to round-trip (page numbers, crop paths,
    # bounding boxes, etc.) goes in **extras:
    page=3,
    box_index=2,
    crop_path="crops/p3_b2.png",
)

# Later, a reviewer (or another tool) lists what's pending:
for p in queue.list_pending():
    item = queue.read_pending(p)
    print(item.source_ref, item.extraction, item.extras)

# Mark as reviewed (optionally with a corrected version):
corrected = MyExtraction(name="ACME Corporation", confidence=1.0)
queue.mark_reviewed(path, corrected=corrected)
```

## Layout

```
<root_dir>/
  pending/
    <int_ms_timestamp>_<safe_source_ref>.json
  reviewed/
    <int_ms_timestamp>_<safe_source_ref>.json
```

Each JSON file is a serialized `ReviewItem`:

```json
{
  "timestamp": 1747082345.123,
  "source_ref": "invoice_2026_05_12.pdf",
  "extraction": { "name": "Acme Co.", "confidence": 0.42 },
  "validation": { "valid": false, "issues": ["confidence below 0.7"] },
  "context": "page 3, box 2",
  "extras": { "page": 3, "box_index": 2, "crop_path": "crops/p3_b2.png" }
}
```

`safe_source_ref` is `source_ref` with all non-`[A-Za-z0-9._-]` characters replaced by `_`.

## API

| Method | Returns | What it does |
|---|---|---|
| `ReviewQueue(root_dir)` | — | Creates `root_dir/pending/` and `root_dir/reviewed/` if missing. |
| `flag_for_review(source_ref, extraction, validation=None, context="", **extras)` | `Path` | Writes a new item to `pending/`. |
| `list_pending()` | `list[Path]` | Returns pending JSON file paths, oldest first. |
| `read_pending(path)` | `ReviewItem` | Parses a pending item from disk. |
| `mark_reviewed(path, corrected=None)` | `ReviewItem` | Moves the file from `pending/` to `reviewed/`; optionally rewrites the extraction first. |

## Dev

```bash
cd D:/agent-tool-review-queue
uv venv
uv pip install -e ".[dev]"
uv run pytest tests/ -v
```

## License

MIT
