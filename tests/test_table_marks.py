"""表格適用等級：用 PDF 座標讀出 ■ 屬於哪一欄。"""
from biosafety_rag.ingest.table_marks import applies_to


def test_tw_interlock_levels():
    # 3.3.11 實體或操作機制：BSL-3、ABSL-3；3.3.12 機械／電子互鎖：只有 BSL-4
    assert applies_to("tw_norm", "3.3.11").startswith("【適用等級】BSL-3；ABSL-3。")
    assert applies_to("tw_norm", "3.3.12").startswith("【適用等級】BSL-4。")


def test_tw_letter_marks():
    assert "S＝套式" in applies_to("tw_norm", "3.3.13")


def test_cbs_columns():
    assert applies_to("cbs", "3.2.15") == "【適用等級】CL3-Ag；CL4。不適用：CL2、CL2-Ag、CL3"
    assert "prions" in applies_to("cbs", "3.1.2")


def test_non_table_docs():
    assert applies_to("drm", "6.6.3") is None
