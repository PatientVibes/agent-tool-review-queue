"""Tests for review_queue."""
from pathlib import Path

import pytest
from pydantic import BaseModel

from review_queue import ReviewItem, ReviewQueue


class FakeExtraction(BaseModel):
    """Sample extraction model."""
    name: str
    confidence: float


def test_flag_for_review_writes_json(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    ext = FakeExtraction(name="x", confidence=0.5)
    p = q.flag_for_review(
        source_ref="doc1.pdf",
        extraction=ext,
        validation={"valid": False, "issues": ["low confidence"]},
        context="page 2 box 1",
    )
    assert p.exists()
    assert p.parent.name == "pending"


def test_list_pending_returns_flagged_items(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    q.flag_for_review("a.pdf", FakeExtraction(name="a", confidence=0.5))
    q.flag_for_review("b.pdf", FakeExtraction(name="b", confidence=0.6))
    pending = q.list_pending()
    assert len(pending) == 2


def test_read_pending_parses_back(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    ext = FakeExtraction(name="acme", confidence=0.5)
    p = q.flag_for_review("doc.pdf", ext, context="ctx")
    item = q.read_pending(p)
    assert isinstance(item, ReviewItem)
    assert item.source_ref == "doc.pdf"
    assert item.extraction["name"] == "acme"
    assert item.context == "ctx"


def test_mark_reviewed_moves_file(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    p = q.flag_for_review("doc.pdf", FakeExtraction(name="x", confidence=0.5))
    assert p.exists()
    q.mark_reviewed(p)
    assert not p.exists()
    assert q.list_pending() == []


def test_mark_reviewed_with_correction(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    p = q.flag_for_review("doc.pdf", FakeExtraction(name="wrong", confidence=0.5))
    corrected = FakeExtraction(name="right", confidence=1.0)
    item = q.mark_reviewed(p, corrected=corrected)
    assert item.extraction["name"] == "right"


def test_extras_round_trip(tmp_path: Path):
    q = ReviewQueue(tmp_path)
    p = q.flag_for_review(
        "doc.pdf",
        FakeExtraction(name="x", confidence=0.5),
        page=3, box_index=2,
    )
    item = q.read_pending(p)
    assert item.extras["page"] == 3
    assert item.extras["box_index"] == 2


def test_flag_for_review_no_collision_same_ms(tmp_path: Path):
    """Two flag_for_review calls in rapid succession must produce distinct files."""
    q = ReviewQueue(tmp_path)
    paths = []
    for i in range(50):
        p = q.flag_for_review(
            source_ref="same.pdf",
            extraction=FakeExtraction(name=f"n{i}", confidence=0.5),
        )
        paths.append(p)
    # All 50 paths must be distinct
    assert len(set(paths)) == 50
    # And all must exist
    assert all(p.exists() for p in paths)


def test_mark_reviewed_raises_on_existing_dest(tmp_path: Path):
    """mark_reviewed must refuse to silently overwrite an existing reviewed file."""
    q = ReviewQueue(tmp_path)
    p1 = q.flag_for_review("doc.pdf", FakeExtraction(name="x", confidence=0.5))
    q.mark_reviewed(p1)

    # Re-create an item with the same eventual reviewed filename
    # (Easiest way: copy the reviewed file back into pending/)
    reviewed_files = list((tmp_path / "reviewed").iterdir())
    assert len(reviewed_files) == 1
    same_name_in_pending = tmp_path / "pending" / reviewed_files[0].name
    same_name_in_pending.write_text(reviewed_files[0].read_text())

    with pytest.raises(FileExistsError):
        q.mark_reviewed(same_name_in_pending)
