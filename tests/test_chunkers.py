import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.ingest.chunkers import clause_chunker, section_chunker  # noqa: E402
from biosafety_rag.models import Page  # noqa: E402


def test_clause_chunker_splits_on_clause_numbers():
    pages = [
        Page("cbs", 29, "3.2.15 \nAnteroom critical doors to be provided with interlocks.\n"
                        "Preventing the simultaneous opening maintains pressure."),
        Page("cbs", 30, "3.2.16 \nChemical decontamination shower doors to be provided with interlocks."),
    ]
    chunks = clause_chunker("cbs", pages)
    clauses = [c.clause for c in chunks]
    assert clauses == ["3.2.15", "3.2.16"]
    assert chunks[0].page_start == 29 and chunks[1].page_start == 30
    assert "simultaneous" in chunks[0].text


def test_section_chunker_keeps_page_range():
    pages = [
        Page("drm", 300, "5.3.6 Security\nThe security level of design shall result from risk assessment."),
        Page("drm", 301, "continued text about threat assessment and DPSM review of the design."),
    ]
    chunks = section_chunker("drm", pages)
    assert chunks[0].clause == "5.3.6"
    assert chunks[0].page_end == 301


def test_router():
    from biosafety_rag.router import mentioned_docs, route

    assert route("列出所有 BSL-3 的檢核項目") == "structured"
    assert route("CBS 3.2.15 是什麼？") == "raw"
    assert mentioned_docs("DRM Desk Guide 怎麼說") == ["drm_guide"]


def test_router_drm_and_desk_guide():
    from biosafety_rag.router import mentioned_docs, route

    assert mentioned_docs("DRM 和 Desk Guide 對通風的說法一致嗎？") == ["drm", "drm_guide"]
    assert mentioned_docs("NIH DRM Desk Guide 怎麼說通風") == ["drm_guide"]
    assert route("列出台灣規範中所有跟正壓防護衣有關的要求") == "structured"
    assert route("各文件對門禁的規定整體來說有什麼差異") == "synthesis"


def test_two_level_subsection_with_title_on_next_line():
    from biosafety_rag.ingest.chunkers import section_chunker
    from biosafety_rag.models import Page

    text = ("CHAPTER 8 – TRAINING PROGRAM\nIntro text about training.\n"
            "8.1\nTraining Needs and Objectives\nA needs assessment is done.\n"
            "CHAPTER 8 – TRAINING PROGRAM\n8.2\nTraining Program Content\nContent here.")
    chunks = section_chunker("cbh", [Page("cbh", 1, text)])
    assert [c.clause for c in chunks] == ["8", "8.1", "8.2"]
