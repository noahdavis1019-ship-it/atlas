import numpy as np
import pandas as pd

from research_desk import build as B


def test_committed_files_are_rounded_cache_files_are_not(tmp_path, monkeypatch):
    """Build 50200919901: scalp_discovery.csv.gz reached 117 MB, over GitHub's 100 MB push
    limit, and the night's outputs were rejected. Committed tables keep 6 significant digits."""
    monkeypatch.setattr(B.config, "PKG_DIR", tmp_path)
    (tmp_path / "data").mkdir()
    df = pd.DataFrame({"x": np.random.default_rng(0).normal(size=2000) / 7, "s": "a"})
    B._write_gz(df, tmp_path / "data" / "t.csv.gz")
    B._write_gz(df, tmp_path / "cache.csv.gz")
    small = pd.read_csv(tmp_path / "data" / "t.csv.gz")
    full = pd.read_csv(tmp_path / "cache.csv.gz")
    assert np.allclose(small["x"], df["x"], rtol=1e-5) and not np.array_equal(small["x"], df["x"])
    assert np.allclose(full["x"], df["x"], rtol=1e-12, atol=0)
    assert (tmp_path / "data" / "t.csv.gz").stat().st_size < (tmp_path / "cache.csv.gz").stat().st_size
