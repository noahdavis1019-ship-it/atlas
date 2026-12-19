"""What QC refuses to build, checked before upload.
- run 50533776049: a file over 64,000 characters (ev_iv_ramp.py at 97,833).
- run 50534637517: a file that imports a compression/encoding package ('zlib'); QC treats encoded or
  compressed data as obfuscated source. Plain-text data only."""
import re
from pathlib import Path

from research_desk.qc import run_qc

QC_MAX_CHARS = 64_000  # QuantConnect's per-file limit, quoted in its refusal of run 50533776049
QC = Path(__file__).resolve().parent.parent / "qc"
BANNED = ("zlib", "base64", "gzip", "lzma", "bz2")


def _uploaded():
    local = {"run_qc.py", "__init__.py"}  # the uploader itself and the package marker are never uploaded
    files = sorted(f for f in QC.glob("*.py") if f.name not in local) + sorted(set(run_qc.SHARED.values()))
    assert len(files) > 5, "too few files found: the tests would pass vacuously"
    return files


def test_every_uploaded_file_fits_the_upload_limit():
    # One reason to fail: a QC algorithm or a SHARED module is longer than 64,000 characters.
    big = {f.name: len(f.read_text()) for f in _uploaded() if len(f.read_text()) > QC_MAX_CHARS}
    assert not big, big


def test_no_uploaded_file_imports_compression_or_encoding():
    # One reason to fail: a QC algorithm or a SHARED module imports zlib/base64/gzip/lzma/bz2.
    pat = re.compile(rf"^\s*(import|from)\s+[^#\n]*\b({'|'.join(BANNED)})\b", re.M)
    bad = {f.name: pat.search(f.read_text()).group(0).strip() for f in _uploaded() if pat.search(f.read_text())}
    assert not bad, bad


def test_iv_ramp_ships_its_window_files_and_they_hold_every_window():
    # One reason to fail: run_qc would not upload a data module ev_iv_ramp.py imports, or the lists lost rows.
    src = (QC / "ev_iv_ramp.py").read_text()
    assert set(run_qc.shared_imports(src)) == {"ev_iv_ramp_win_a", "ev_iv_ramp_win_b"}
    ns_a, ns_b = {}, {}
    exec((QC / "ev_iv_ramp_win_a.py").read_text(), ns_a)
    exec((QC / "ev_iv_ramp_win_b.py").read_text(), ns_b)
    assert len(ns_a["EVENTS"]) == 1465 and len(ns_b["CONTROLS"]) == 1197
    assert all(len(t.split(":")) == 4 for t in ns_a["EVENTS"] + ns_b["CONTROLS"])
