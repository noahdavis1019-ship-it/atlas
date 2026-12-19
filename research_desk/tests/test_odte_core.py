"""odte_core is v1's 0DTE arithmetic, shared with v2: it must stay identical to qc/odte_spy.py."""
from __future__ import annotations

import inspect

from research_desk import odte_core as core
from research_desk.qc import odte_spy as v1, run_qc

NAMES = ["px", "open_credit", "close_cash", "mid_cost", "commission", "intrinsic", "max_risk",
         "nearest", "cell", "welch_t", "fmt"]


def test_every_shared_function_is_v1_verbatim():
    for n in NAMES:
        assert inspect.getsource(getattr(core, n)) == inspect.getsource(getattr(v1, n)), n
    assert (core.COMM, core.CRASH, core.H1_END) == (v1.COMM, v1.CRASH, v1.H1_END)


def test_run_qc_uploads_it_when_an_algorithm_imports_it():
    assert run_qc.shared_imports("from odte_core import px\n") == ["odte_core"]
    assert run_qc.SHARED["odte_core"].name == "odte_core.py" and run_qc.SHARED["odte_core"].exists()
