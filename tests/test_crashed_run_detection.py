"""Test V2-016 crashed-run detection and timezone formatting."""
from __future__ import annotations

from atlas import cli
from atlas.record.store import Store


def test_crashed_run_shows_in_front(tmp_path, capsys):
    """atlas front displays 'CRASHED' for runs with finished_at=NULL.

    V2-016: Make dead jobs visible. A nightly run that crashed before
    calling finish_run() will have finished_at=NULL in the database.
    """
    store = Store(tmp_path / "test.sqlite")

    # Create a crashed nightly run (started but never finished)
    run_id = store.start_run("nightly")
    # DO NOT call finish_run - simulates a crash

    # atlas front should detect the crash
    ret = cli.cmd_front(store, broker=None)
    out = capsys.readouterr().out

    assert ret == 0
    assert "CRASHED" in out
    assert "last nightly:" in out


def test_format_timestamp_et_across_dst():
    """_format_timestamp_et() converts UTC to ET across DST boundary.

    V2-016: Timezone labels everywhere. Test both EST and EDT conversions.

    DST transitions in 2026:
    - Spring forward: 2026-03-08 02:00 EST → 03:00 EDT (UTC-4)
    - Fall back: 2026-11-01 02:00 EDT → 01:00 EST (UTC-5)
    """
    # Winter (EST = UTC-5): 2026-01-15 20:00:00 UTC → 2026-01-15 15:00:00 EST
    winter_utc = "2026-01-15T20:00:00Z"
    winter_et = cli._format_timestamp_et(winter_utc)
    assert winter_et == "2026-01-15 15:00:00 ET"

    # Summer (EDT = UTC-4): 2026-07-15 18:00:00 UTC → 2026-07-15 14:00:00 EDT
    summer_utc = "2026-07-15T18:00:00Z"
    summer_et = cli._format_timestamp_et(summer_utc)
    assert summer_et == "2026-07-15 14:00:00 ET"

    # Verify the offset difference (5 hours in winter, 4 hours in summer)
    # Both convert from UTC to "ET" label (user doesn't care about EST vs EDT distinction)
