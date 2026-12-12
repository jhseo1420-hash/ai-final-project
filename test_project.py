from collections import Counter
from pathlib import Path

import pytest

import config
import main


ROOT = Path(__file__).resolve().parent
SETTINGS = config.설정()
CSV_PATH = ROOT / SETTINGS["파일"]


def _row(value, date="2026-01-01", category="낮잠"):
    return {
        SETTINGS["날짜열"]: date,
        SETTINGS["분류열"]: category,
        SETTINGS["수치열"]: value,
    }


def test_reads_actual_sleep_csv():
    rows = main.읽기(str(CSV_PATH))

    assert len(rows) == 96


@pytest.mark.parametrize(
    "query",
    ["2026-03-03", "낮잠", "23:30"],
)
def test_search_finds_partial_matches_in_any_column(query):
    rows = main.읽기(str(CSV_PATH))

    matches = main.찾기(rows, query)

    assert rows[0] in matches


@pytest.mark.parametrize("query", ["", "   "])
def test_search_with_empty_query_returns_no_rows(query):
    rows = main.읽기(str(CSV_PATH))

    assert main.찾기(rows, query) == []


def test_search_summary_shows_count_and_record_fields():
    row = _row("23:30~05:30", date="2026-03-03")

    summary = main.검색결과_요약([row], SETTINGS)

    assert summary == "검색 결과: 1건\n\n2026-03-03 | 낮잠 | 23:30~05:30"
    assert main.검색결과_요약([], SETTINGS) == "검색 결과가 없습니다."


def test_overall_summary_shows_category_stats_and_excluded_rows():
    rows = [
        _row("8", date="2026-01-01", category="밤잠"),
        _row("23:00~01:00", date="2026-01-02", category="낮잠"),
        _row("", date="2026-01-03", category="낮잠"),
    ]

    summary = main.전체_요약(rows, SETTINGS)

    assert "전체 CSV 행 수: 3건" in summary
    assert "분석 가능한 행 수: 2건" in summary
    assert "제외한 행 수: 1건" in summary
    assert "낮잠: 2 시간 · 1건 · 최댓값 2 시간" in summary
    assert "밤잠: 8 시간 · 1건 · 최댓값 8 시간" in summary
    assert "전체 평균: 5.0 시간" in summary


def test_excludes_rows_with_blank_sleep_duration():
    rows = main.읽기(str(CSV_PATH))

    kept, discarded = main.정제(rows, SETTINGS)

    assert len(kept) == 92
    assert discarded == {"수치가 비어 있음": 4, "숫자가 아님": 0, "범위 밖": 0}


@pytest.mark.parametrize("raw, expected", [("0", 0), ("8", 8), ("24", 24)])
def test_converts_integer_text_to_integer(raw, expected):
    kept, discarded = main.정제([_row(raw)], SETTINGS)

    assert kept == [("2026-01-01", "낮잠", expected)]
    assert type(kept[0][2]) is int
    assert sum(discarded.values()) == 0


@pytest.mark.parametrize(
    "raw, expected",
    [("23:30~05:30", 6), ("14:30~17:30", 3)],
)
def test_converts_time_ranges_to_duration(raw, expected):
    kept, discarded = main.정제([_row(raw)], SETTINGS)

    assert kept == [("2026-01-01", "낮잠", expected)]
    assert type(kept[0][2]) is int
    assert sum(discarded.values()) == 0


def test_keeps_24_hour_records_in_actual_csv():
    rows = main.읽기(str(CSV_PATH))

    kept, _ = main.정제(rows, SETTINGS)
    full_day_records = [row for row in kept if row[2] == 24]

    assert len(full_day_records) == 2
    assert max(row[2] for row in kept if row[1] == "낮잠") == 24
    assert max(row[2] for row in kept if row[1] == "밤잠") == 24


def test_keeps_every_non_range_numeric_record_from_actual_csv():
    rows = main.읽기(str(CSV_PATH))
    expected = Counter(
        (
            row[SETTINGS["날짜열"]],
            row[SETTINGS["분류열"]],
            int(row[SETTINGS["수치열"]]),
        )
        for row in rows
        if row[SETTINGS["수치열"]]
        and "~" not in row[SETTINGS["수치열"]]
    )

    kept, _ = main.정제(rows, SETTINGS)
    actual_numeric_records = Counter(
        row for row in kept if isinstance(row[2], int)
    )

    assert not (expected - actual_numeric_records)


def test_actual_csv_summary_includes_all_valid_records(capsys):
    rows = main.읽기(str(CSV_PATH))
    kept, _ = main.정제(rows, SETTINGS)

    main.분석하고_출력하기(kept, SETTINGS)
    output = capsys.readouterr().out
    lines = output.splitlines()

    def section_rows(header):
        start = lines.index(header) + 1
        return [line for line in lines[start:] if line.strip()][:2]

    assert section_rows("[분류별 합계]") == [
        "  %-12s %10s %s" % ("낮잠", "239", "시간"),
        "  %-12s %10s %s" % ("밤잠", "226", "시간"),
    ]
    assert section_rows("[분류별 건수]") == [
        "  %-12s %10s 건" % ("낮잠", "52"),
        "  %-12s %10s 건" % ("밤잠", "40"),
    ]
    assert section_rows("[분류별 최댓값]") == [
        "  %-12s %10s %s" % ("낮잠", "24", "시간"),
        "  %-12s %10s %s" % ("밤잠", "24", "시간"),
    ]
    assert "전체 평균: 5.1 시간" in output