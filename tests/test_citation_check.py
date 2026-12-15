import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.models import Chunk, Citation, Hit  # noqa: E402
from biosafety_rag.verify.citation_check import check_citation  # noqa: E402

CHUNK = Chunk(
    chunk_id="cbs::3.2.15::0", doc_id="cbs", clause="3.2.15", heading=None,
    page_start=29, page_end=29, lang="en", authority="採用之標準",
    text="3.2.15\nAnteroom critical doors to be provided with\nmechanical or electronic interlocks",
)
EVIDENCE = [Hit(CHUNK, 0.9)]


def test_quote_across_line_break_passes():
    c = Citation("cbs", "3.2.15", 29, "Anteroom critical doors to be provided with mechanical")
    assert check_citation(c, EVIDENCE).ok


def test_made_up_quote_fails():
    c = Citation("cbs", "3.2.15", 29, "doors must be painted red")
    assert not check_citation(c, EVIDENCE).ok


def test_wrong_page_fails():
    c = Citation("cbs", "3.2.15", 99, "Anteroom critical doors")
    assert not check_citation(c, EVIDENCE).ok


def test_wrong_clause_fails():
    c = Citation("cbs", "3.2.16", 29, "Anteroom critical doors")
    assert not check_citation(c, EVIDENCE).ok


def test_doc_not_in_evidence_fails():
    c = Citation("drm", None, 29, "Anteroom critical doors")
    assert not check_citation(c, EVIDENCE).ok
