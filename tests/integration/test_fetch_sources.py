"""FR-48 (ADR-032 g): live fetch of official text saves a NEW version beside the cited snapshot.

The cited files (data/sources/<name>.json) are what the rules' evidence_ref points to; a fetch
must never overwrite them. It saves data/sources/versions/<name>/<as_of>-FETCHED.json, refuses
to replace a different file of the same name, writes nothing if any cited clause cannot be found,
and the saved version is then compared by the existing source re-check. These tests use a fake
fetcher: no network."""

import json
from pathlib import Path

import pytest
from scripts.fetch_sources import (
    FetchError,
    clean_mdr_text,
    fetch_ecfr,
    fetch_mdr,
    latest_ecfr_date,
    main,
    mdr_excerpts,
    save_version,
)

from labeltwin.rules.source_recheck import list_versions, load_snapshot, recheck

REPO = Path(__file__).resolve().parents[2]
SECTIONS = ["801.1", "801.20", "801.30", "801.40", "801.109"]


def cited(name: str) -> dict[str, object]:
    doc: dict[str, object] = json.loads((REPO / "data/sources" / name).read_text("utf-8"))
    return doc


def ecfr_fake(texts: dict[str, str], date: str = "2026-12-03"):  # type: ignore[no-untyped-def]
    calls: list[str] = []

    def get(url: str, headers: dict[str, str]) -> bytes:
        calls.append(url)
        if url.endswith("/titles.json"):
            return json.dumps(
                {"titles": [{"number": 20}, {"number": 21, "up_to_date_as_of": date}]}
            ).encode()
        section = url.rsplit("section=", 1)[1]
        assert f"/full/{date}/title-21.xml" in url
        return f"<SECTION><P>{texts[section]}</P></SECTION>".encode()

    return get, calls


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    """A copy of the real cited snapshots in a temporary data/sources folder."""
    out = tmp_path / "sources"
    out.mkdir()
    for name in ("ecfr-21-801.json", "eu-mdr-2017-745.json"):
        (out / name).write_bytes((REPO / "data/sources" / name).read_bytes())
    return out


def test_latest_ecfr_date_comes_from_the_titles_list() -> None:
    get, calls = ecfr_fake({})
    assert latest_ecfr_date(get) == "2026-12-03"
    assert calls == ["https://www.ecfr.gov/api/versioner/v1/titles.json"]


def test_unchanged_ecfr_text_is_saved_as_a_new_version_and_the_cited_file_is_untouched(
    sources: Path,
) -> None:
    excerpts = cited("ecfr-21-801.json")["excerpts"]
    assert isinstance(excerpts, dict)
    get, _ = ecfr_fake(excerpts)
    before = (sources / "ecfr-21-801.json").read_bytes()
    doc = fetch_ecfr(get, latest_ecfr_date(get))
    path, written = save_version(sources, "ecfr-21-801", doc)
    assert written and path == sources / "versions/ecfr-21-801/2026-12-03-FETCHED.json"
    assert (sources / "ecfr-21-801.json").read_bytes() == before
    saved = load_snapshot(path)
    assert saved.provenance == "PUBLIC_FETCHED" and saved.as_of == "2026-12-03"
    assert saved.integrity_ok and saved.source_id == "ECFR-21-801"
    report = recheck(load_snapshot(sources / "ecfr-21-801.json"), saved, {"801.109": ("R",)})
    assert report.verdict == "NO_CITED_CHANGE"
    assert [v.name for v in list_versions(sources, "ecfr-21-801")] == [path.name]


def test_a_changed_clause_is_found_by_the_re_check(sources: Path) -> None:
    excerpts = dict(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[call-overload]
    excerpts["801.109"] = excerpts["801.109"].replace("Rx only", "Rx ONLY - CHANGED", 1)
    get, _ = ecfr_fake(excerpts)
    path, _ = save_version(sources, "ecfr-21-801", fetch_ecfr(get, "2026-12-03"))
    report = recheck(
        load_snapshot(sources / "ecfr-21-801.json"), load_snapshot(path), {"801.109": ("R",)}
    )
    assert report.verdict == "REVIEW_REQUIRED"


def test_saving_the_same_text_again_writes_nothing(sources: Path) -> None:
    get, _ = ecfr_fake(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[arg-type]
    doc = fetch_ecfr(get, "2026-12-03")
    first, written = save_version(sources, "ecfr-21-801", doc)
    stamp = first.stat().st_mtime_ns
    again, written_again = save_version(sources, "ecfr-21-801", fetch_ecfr(get, "2026-12-03"))
    assert (again, written, written_again) == (first, True, False)
    assert first.stat().st_mtime_ns == stamp


def test_different_text_under_an_existing_name_is_refused(sources: Path) -> None:
    excerpts = dict(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[call-overload]
    get, _ = ecfr_fake(excerpts)
    first, _ = save_version(sources, "ecfr-21-801", fetch_ecfr(get, "2026-12-03"))
    original = first.read_bytes()
    excerpts["801.1"] = "something else"
    get2, _ = ecfr_fake(excerpts)
    with pytest.raises(FetchError, match="not overwritten"):
        save_version(sources, "ecfr-21-801", fetch_ecfr(get2, "2026-12-03"))
    assert first.read_bytes() == original


def test_a_version_of_another_document_or_without_a_cited_file_is_refused(sources: Path) -> None:
    get, _ = ecfr_fake(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[arg-type]
    doc = fetch_ecfr(get, "2026-12-03")
    with pytest.raises(FetchError, match="source_id"):
        save_version(sources, "eu-mdr-2017-745", doc)
    with pytest.raises(FetchError, match="no cited snapshot"):
        save_version(sources, "unknown-source", doc)
    assert not (sources / "versions").exists()


def test_an_empty_section_stops_the_fetch_and_writes_nothing(sources: Path) -> None:
    excerpts = dict(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[call-overload]
    excerpts["801.40"] = "   "
    get, _ = ecfr_fake(excerpts)
    with pytest.raises(FetchError, match="801.40"):
        fetch_ecfr(get, "2026-12-03")


MDR_PAGE = (
    "<html><body><p>▼B</p><p>Article 20 CE marking of conformity</p><p>1. Devices ... "
    "►M1 shall bear ◄ the CE marking.</p><p>Article 21 Devices for special purposes</p>"
    "<p>Article 27 Unique Device Identification system</p><p>1. The UDI system ...</p>"
    "<p> 5. Economic operators ...</p><p>23.2. Information on the label</p>"
    "<p>(a) the name ... </p><p>23.3. Information on the packaging</p></body></html>"
)


def test_consolidated_markers_are_removed_before_clauses_are_cut() -> None:
    text = clean_mdr_text(MDR_PAGE)
    assert "▼" not in text and "►" not in text and "◄" not in text and "M1" not in text
    excerpts = mdr_excerpts(text)
    assert set(excerpts) == {"Article 20", "Article 27(1)-(4)", "Annex I 23.2"}
    assert excerpts["Article 20"].startswith("Article 20 CE marking of conformity")
    assert "shall bear the CE marking" in excerpts["Article 20"]
    assert excerpts["Annex I 23.2"].endswith("(a) the name ...")


def test_a_missing_mdr_clause_stops_the_fetch() -> None:
    with pytest.raises(FetchError, match="Annex I 23.2"):
        mdr_excerpts(clean_mdr_text(MDR_PAGE.replace("23.2. Information on the label", "")))


def test_mdr_needs_an_explicit_celex_and_dates_a_consolidated_version(sources: Path) -> None:
    urls: list[str] = []

    def get(url: str, headers: dict[str, str]) -> bytes:
        urls.append(url)
        return MDR_PAGE.encode()

    doc = fetch_mdr(get, "02017R0745-20250110")
    assert urls == ["https://publications.europa.eu/resource/celex/02017R0745-20250110"]
    assert doc["as_of"] == "2025-01-10" and doc["source_id"] == "EU-MDR-2017-745"
    path, written = save_version(sources, "eu-mdr-2017-745", doc)
    assert written and path.name == "2025-01-10-FETCHED.json"
    with pytest.raises(FetchError, match="CELEX"):
        fetch_mdr(get, "32017R0745; rm -rf /")


def test_main_fetches_only_what_is_asked_and_never_writes_cited_files(sources: Path) -> None:
    get, calls = ecfr_fake(cited("ecfr-21-801.json")["excerpts"])  # type: ignore[arg-type]
    before = {p.name: p.read_bytes() for p in sources.glob("*.json")}
    assert main(["--ecfr"], get=get, sources_dir=sources) == 0
    assert {p.name: p.read_bytes() for p in sources.glob("*.json")} == before
    assert not any("publications.europa.eu" in u for u in calls)
    assert (sources / "versions/ecfr-21-801/2026-12-03-FETCHED.json").is_file()
    assert main([], get=get, sources_dir=sources) == 2  # nothing asked for
