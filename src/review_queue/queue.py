"""Human-in-loop review queue.

Source: agent-harness-card-extractor/card_extractor/review.py.
Genericized: accepts any Pydantic BaseModel as the extraction
(was hardcoded to CardExtraction); crop_path / page / box_index
moved to optional **extras kwargs.
"""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ReviewItem(BaseModel):
    """One item in the review queue."""

    timestamp: float
    source_ref: str
    extraction: dict
    validation: dict = {}
    context: str = ""
    extras: dict = {}


class ReviewQueue:
    """File-backed queue for low-confidence agent outputs awaiting human review.

    Layout:
        <root>/pending/<timestamp>_<safe_source_ref>.json
        <root>/reviewed/<timestamp>_<safe_source_ref>.json
    """

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.pending_dir = root_dir / "pending"
        self.reviewed_dir = root_dir / "reviewed"
        self.pending_dir.mkdir(parents=True, exist_ok=True)
        self.reviewed_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_filename(source_ref: str) -> str:
        """Strip filesystem-unsafe characters from a source reference."""
        return re.sub(r"[^A-Za-z0-9._-]", "_", source_ref)

    def flag_for_review(
        self,
        source_ref: str,
        extraction: BaseModel,
        validation: Optional[dict] = None,
        context: str = "",
        **extras: Any,
    ) -> Path:
        """Write item to <root>/pending/<timestamp>_<source_ref>.json. Returns the path."""
        ts = time.time()
        safe_ref = self._safe_filename(source_ref)
        unique_suffix = uuid.uuid4().hex[:8]
        path = self.pending_dir / f"{int(ts * 1000)}_{safe_ref}_{unique_suffix}.json"
        item = ReviewItem(
            timestamp=ts,
            source_ref=source_ref,
            extraction=extraction.model_dump(),
            validation=validation or {},
            context=context,
            extras=extras,
        )
        path.write_text(item.model_dump_json(indent=2), encoding="utf-8")
        return path

    def list_pending(self) -> list[Path]:
        """List pending review items, oldest first."""
        return sorted(self.pending_dir.glob("*.json"))

    def read_pending(self, path: Path) -> ReviewItem:
        """Parse a pending item from disk."""
        return ReviewItem.model_validate_json(path.read_text(encoding="utf-8"))

    def mark_reviewed(
        self,
        path: Path,
        corrected: Optional[BaseModel] = None,
    ) -> ReviewItem:
        """Move <path> from pending/ to reviewed/.

        If `corrected` is provided, the stored extraction is updated to
        the corrected version before the move. Uses atomic rename to
        prevent inconsistent state on crash.

        Raises:
            FileExistsError: if a reviewed file with the same name already
                exists (caller should resolve the conflict explicitly).
        """
        item = self.read_pending(path)
        if corrected is not None:
            item = ReviewItem(
                timestamp=item.timestamp,
                source_ref=item.source_ref,
                extraction=corrected.model_dump(),
                validation=item.validation,
                context=item.context,
                extras=item.extras,
            )
            # Update the source file in place before the rename
            path.write_text(item.model_dump_json(indent=2), encoding="utf-8")

        dest = self.reviewed_dir / path.name
        if dest.exists():
            raise FileExistsError(
                f"Reviewed file already exists at {dest}; "
                "resolve manually before retrying."
            )
        path.rename(dest)
        return item
