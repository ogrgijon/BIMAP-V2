from __future__ import annotations

import pytest

from bimap.data.sql_source import SqlSource, check_select_only


@pytest.mark.parametrize("query", [
    "DROP TABLE t", "DELETE FROM t", "SELECT 1; DROP TABLE t", "select 1;select 2",
    "  UPDATE t SET a=1", "WITH x AS (SELECT 1) DELETE FROM t",
])
def test_non_select_or_stacked_queries_are_rejected(query):
    with pytest.raises(ValueError):
        check_select_only(query)


def test_single_select_is_accepted_and_trailing_semicolon_stripped():
    assert check_select_only("  SELECT a FROM t ;  ") == "SELECT a FROM t"


def test_fetch_runs_select_and_refuses_stacked(tmp_path):
    import sqlite3

    db = tmp_path / "d.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE t (a INTEGER)")
    con.execute("INSERT INTO t VALUES (1), (2)")
    con.commit()
    con.close()
    url = f"sqlite:///{db.as_posix()}"
    assert SqlSource(url, "SELECT a FROM t ORDER BY a;").fetch() == [{"a": 1}, {"a": 2}]
    with pytest.raises(ValueError):
        SqlSource(url, "SELECT a FROM t; DROP TABLE t").fetch()
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM t").fetchone()[0] == 2     # still there


@pytest.mark.parametrize("expr", ["9**9**9**9", "'a'*10**10", "value**100000", "2**5000"])
def test_transform_cannot_hang_or_exhaust_memory(expr):
    from bimap.ui.main_window import _safe_eval_transform

    with pytest.raises(ValueError):
        _safe_eval_transform(expr, 3)


def test_transform_still_does_normal_arithmetic():
    from bimap.ui.main_window import _safe_eval_transform

    assert _safe_eval_transform("round(value * 1.5, 1) + 2**3", 4) == 14.0
    assert _safe_eval_transform("str(value) * 3", 7) == "777"
