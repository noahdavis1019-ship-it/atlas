"""QC refuses an uploaded file over 64,000 characters (run 50533776049, ev_iv_ramp.py at 97,833).
One reason to fail: some research_desk/qc/*.py file is too long to upload."""
from pathlib import Path

QC_MAX_CHARS = 64_000  # QuantConnect's per-file limit, quoted in its refusal of run 50533776049


def test_every_qc_file_fits_the_upload_limit():
    qc = Path(__file__).resolve().parent.parent / "qc"
    files = sorted(qc.glob("*.py"))
    assert files, "no QC files found: the test would pass vacuously"
    big = {f.name: len(f.read_text()) for f in files if len(f.read_text()) > QC_MAX_CHARS}
    assert not big, big
