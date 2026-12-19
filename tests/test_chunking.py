from pathlib import Path

from app.chunking import chunk_document, split_sections


HANDBOOK = Path(__file__).resolve().parent.parent / "corpus" / "helios-labs" / "employee-handbook.md"


def test_sections_keep_heading_path():
    text = HANDBOOK.read_text(encoding="utf-8")
    sections = split_sections(text)
    paths = [path for path, _ in sections]
    assert any("Paid time off" in path for path in paths)
    assert any(path.startswith("Helios Labs Employee Handbook") for path in paths)


def test_chunking_emits_overlapping_metadata():
    text = HANDBOOK.read_text(encoding="utf-8")
    chunks = chunk_document(
        path=HANDBOOK,
        text=text,
        doc_id="helios-labs/employee-handbook",
        chunk_size=280,
        overlap=40,
    )
    assert len(chunks) >= 4
    assert all(chunk.doc_id.endswith("employee-handbook") for chunk in chunks)
    assert all(chunk.chunk_id.startswith("helios-labs/employee-handbook:") for chunk in chunks)
    pto = [chunk for chunk in chunks if "18 days" in chunk.text]
    assert pto, "PTO fact should survive chunking"
    assert any("Paid time off" in chunk.section for chunk in pto)
