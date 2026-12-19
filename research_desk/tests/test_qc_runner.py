"""QC runner: per-request hashed auth, compile -> backtest -> statistics; no keys -> skip.
No network: a fake session answers the API."""
from __future__ import annotations

import hashlib
from pathlib import Path

from research_desk.qc import run_qc


class Resp:
    def __init__(self, js):
        self._js = js

    def json(self):
        return self._js


class S:
    def __init__(self):
        self.calls, self.n_bt = [], 0

    def post(self, url, json=None, auth=None, headers=None, timeout=None):
        path = url.split("/api/v2/")[1]
        self.calls.append((path, auth, headers))
        if path == "projects/create":
            return Resp({"success": True, "projects": [{"projectId": 7}]})
        if path == "files/update":
            return Resp({"success": True})
        if path == "compile/create":
            return Resp({"success": True, "compileId": "c1"})
        if path == "compile/read":
            return Resp({"success": True, "state": "BuildSuccess"})
        if path == "backtests/create":
            return Resp({"success": True, "backtest": {"backtestId": "b1"}})
        if path == "backtests/read":
            self.n_bt += 1
            done = self.n_bt > 1
            stats = self.n_bt > 2  # completed one read before the statistics appear
            return Resp({"success": True, "backtest": {"completed": done,
                         "statistics": {"Sharpe Ratio": "1.1"} if stats else {}}})
        if path == "projects/read":
            return Resp({"success": True, "projects": [
                {"projectId": 5, "name": "atlas-desk/a", "created": "2026-12-16 04:00:00"},
                {"projectId": 7, "name": "atlas-desk/a", "created": "2026-12-16 05:00:00"},
                {"projectId": 9, "name": "atlas-desk/other", "created": "2026-12-16 06:00:00"}]})
        if path == "backtests/list":
            assert json["projectId"] == 7
            return Resp({"success": True, "backtests": [{"backtestId": "old", "created": "2026-12-16 05:01:00"},
                                                        {"backtestId": "b1", "created": "2026-12-16 05:02:00"}]})
        if path == "backtests/read/log":
            if json["end"] - json["start"] > 200:  # the real API refuses larger pages (run 50279698086)
                return Resp({"success": False, "errors": ["Log lines can be read in pages up to 200 lines"]})
            n = 300
            st, en = json["start"], min(json["end"], n)
            return Resp({"success": True, "logs": [f"EV,{i}" for i in range(st, en)], "length": n})
        if path == "backtests/orders/read":
            n = 250
            st, en = json["start"], min(json["end"], n)
            return Resp({"success": True, "orders": [{"id": i, "symbol": {"value": "X"}} for i in range(st, en)]})
        raise AssertionError(path)


def test_run_hashes_token_per_request_and_returns_statistics(tmp_path):
    algo = tmp_path / "a.py"
    algo.write_text("# algo")
    s = S()
    res = run_qc.run(algo, run_qc.QC("123", "tok", session=s), sleep=lambda _: None)
    assert res["statistics"] == {"Sharpe Ratio": "1.1"} and res["backtest_id"] == "b1"
    assert [o["id"] for o in res["orders"]] == list(range(250))  # paged by 100
    assert res["logs"] == [f"EV,{i}" for i in range(300)]  # paged by 200: per-event rows come from the log
    for _, auth, headers in s.calls:
        assert auth[0] == "123" and auth[1] == hashlib.sha256(f"tok:{headers['Timestamp']}".encode()).hexdigest()
        assert "tok" not in auth[1]


def test_no_keys_is_a_skip(monkeypatch, capsys):
    monkeypatch.delenv("QC_USER_ID", raising=False)
    monkeypatch.delenv("QC_API_TOKEN", raising=False)
    assert run_qc.main(["x.py"]) == 0
    assert "skipped" in capsys.readouterr().out


def test_main_writes_orders_with_stdlib_only(tmp_path, monkeypatch):
    # run 49718455635 died on "import pandas": the QC workflow installs requests alone
    import csv, gzip, inspect
    assert "import pandas" not in inspect.getsource(run_qc)
    monkeypatch.setenv("QC_USER_ID", "1")
    monkeypatch.setenv("QC_API_TOKEN", "t")
    monkeypatch.setattr(run_qc, "OUT", tmp_path)
    monkeypatch.setattr(run_qc, "run", lambda algo, qc: {
        "statistics": {}, "backtest": {}, "orders": [{"id": 1, "symbol": {"value": "X"}, "quantity": -5,
                                                      "price": 10.0, "tag": "entry"}]})
    assert run_qc.main([str(tmp_path / "a.py")]) == 0
    f = next(tmp_path.glob("*.orders.csv.gz"))
    rows = list(csv.DictReader(gzip.open(f, "rt")))
    assert rows[0]["symbol"] == "X" and rows[0]["tag"] == "entry"


def test_latest_collects_newest_backtest_without_starting_one(tmp_path):
    algo = tmp_path / "a.py"
    algo.write_text("# algo")
    s = S()
    res = run_qc.latest(algo, run_qc.QC("123", "tok", session=s), sleep=lambda _: None)
    assert res["project_id"] == 7 and res["backtest_id"] == "b1"
    assert not any(p in ("projects/create", "backtests/create", "compile/create") for p, _, _ in s.calls)


def test_latest_finds_qc_renamed_duplicates_and_picks_the_newest():
    # Real API (run 50326668370): QC renames a duplicate project "<name> 1", "<name> 2", ...
    # The exact-name filter matched only the day's first project (41219962), so --latest
    # re-collected the 09:15 backtest twice (runs 50280647236, 50326418684). Newest = highest id.
    s = S()
    projects = [{"projectId": 41219962, "name": "atlas-desk/a", "created": "2026-12-18 09:15:55"},
                {"projectId": 41223808, "name": "atlas-desk/a 3", "created": "2026-12-18 10:50:00"},
                {"projectId": 41224100, "name": "atlas-desk/ab 7", "created": "2026-12-18 11:00:00"}]
    orig = s.post

    def post(url, json=None, **kw):
        path = url.split("/api/v2/")[1]
        if path == "projects/read":
            s.calls.append((path, kw.get("auth"), kw.get("headers")))
            return Resp({"success": True, "projects": projects})
        if path == "backtests/list":
            assert json["projectId"] == 41223808, json["projectId"]
            return Resp({"success": True, "backtests": [{"backtestId": "b1", "created": "2026-12-18 10:50:30"}]})
        return orig(url, json=json, **kw)
    s.post = post
    res = run_qc.latest(Path("a.py"), run_qc.QC("1", "t", session=s), sleep=lambda _: None)
    assert res["project_id"] == 41223808


def test_read_calls_retry_a_timeout_but_create_calls_do_not():
    """Run 50189380790: one 60 s read timeout on backtests/read stopped the runner while the
    backtest kept running on QC. Reads retry; creates never do (a retry could start a second
    backtest on the one-node account)."""
    import requests as rq
    from research_desk.qc import run_qc as R

    class S:
        def __init__(self):
            self.n = 0

        def post(self, url, **kw):
            self.n += 1
            if self.n == 1:
                raise rq.exceptions.ReadTimeout("slow")
            class Resp:
                def json(self_inner):
                    return {"success": True, "ok": self.n}
            return Resp()

    qc = R.QC("u", "t", session=S())
    assert qc.post("backtests/read", projectId=1, _sleep=lambda s: None)["ok"] == 2
    qc2 = R.QC("u", "t", session=S())
    import pytest
    with pytest.raises(rq.exceptions.ReadTimeout):
        qc2.post("backtests/create", projectId=1, _sleep=lambda s: None)


def test_stop_deletes_only_an_unfinished_newest_backtest():
    """The 20-year edge_rsi2_dip run held the account's one node after Noah moved to 4 years."""
    from research_desk.qc import run_qc as R
    from pathlib import Path

    class Fake:
        def __init__(self, done):
            self.done, self.calls = done, []

        def post(self, path, **body):
            self.calls.append(path)
            if path == "projects/read":
                return {"projects": [{"name": "atlas-desk/x", "projectId": 7, "created": "1"}]}
            if path == "backtests/list":
                return {"backtests": [{"backtestId": "b1", "created": "1", "completed": self.done}]}
            return {"success": True}

    f = Fake(done=False)
    assert R.stop(Path("x.py"), f) == "b1" and "backtests/delete" in f.calls
    f = Fake(done=True)
    assert R.stop(Path("x.py"), f) is None and "backtests/delete" not in f.calls


def test_collect_keeps_polling_through_timeouts():
    """Run 50192508408 (gap_fade_put_spread): option backtests answer backtests/read slowly; five
    retries were not enough and the runner died while QC kept running the backtest."""
    import requests as rq
    from pathlib import Path
    from research_desk.qc import run_qc as R

    class Fake:
        def __init__(self):
            self.n = 0

        def post(self, path, **body):
            if path == "backtests/read":
                self.n += 1
                if self.n <= 8:
                    raise rq.exceptions.ReadTimeout("slow")
                return {"backtest": {"completed": True, "statistics": {"Sharpe Ratio": "1"}}}
            return {"orders": []}

    res = R._collect(Fake(), 1, "b", Path("x.py"), lambda s: None, 0)
    assert res["statistics"] == {"Sharpe Ratio": "1"}


def test_stop_looks_in_the_newest_renamed_project():
    # Same shape as --latest (run 50326668370): the running backtest lives in "<name> N".
    from research_desk.qc import run_qc as R

    class Fake:
        def __init__(self):
            self.calls = []

        def post(self, path, **body):
            self.calls.append((path, body.get("projectId")))
            if path == "projects/read":
                return {"projects": [{"name": "atlas-desk/x", "projectId": 7, "created": "2026-12-18 09:00:00"},
                                     {"name": "atlas-desk/x 1", "projectId": 9, "created": "2026-12-18 10:00:00"}]}
            if path == "backtests/list":
                done = body["projectId"] == 7
                return {"backtests": [{"backtestId": f"b{body['projectId']}", "created": "1", "completed": done}]}
            return {"success": True}

    f = Fake()
    assert R.stop(Path("x.py"), f) == "b9" and ("backtests/delete", 9) in f.calls


def test_run_uploads_a_shared_module_the_algorithm_imports(tmp_path):
    # QC builds only the project's files: research_desk/market_levels.py must travel with main.py
    algo = tmp_path / "a.py"
    algo.write_text("from AlgorithmImports import *\nfrom market_levels import net_gex\n")
    s = S()
    created = []
    orig = s.post

    def post(url, json=None, **kw):
        if url.split("/api/v2/")[1] == "files/create":
            created.append((json["name"], json["content"]))
            return Resp({"success": True})
        return orig(url, json=json, **kw)
    s.post = post
    run_qc.run(algo, run_qc.QC("1", "t", session=s), sleep=lambda _: None)
    src = (Path(run_qc.__file__).parent.parent / "market_levels.py").read_text()
    assert created == [("market_levels.py", src)]


def test_run_uploads_nothing_extra_for_a_plain_algorithm(tmp_path):
    algo = tmp_path / "a.py"
    algo.write_text("# no shared imports; mentions market_levels only in a comment\n")
    s = S()
    run_qc.run(algo, run_qc.QC("1", "t", session=s), sleep=lambda _: None)
    assert not any(p == "files/create" for p, _, _ in s.calls)
