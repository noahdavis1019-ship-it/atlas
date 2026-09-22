"""K-1: Snapshot timestamps must be stored in UTC and compared as datetime objects.

Before K-1: reconcile.py:97 stored broker.clock().timestamp.isoformat() with ET offset intact,
and reconcile.py:165 compared timestamps as ISO strings. String comparison of mixed offsets
sorted a pre-snapshot UTC fill after an ET-offset snapshot (Actions run 35796330928, $10.00).

After K-1: Snapshot timestamp converted to UTC before storing (always ends with Z per GLOSSARY),
and comparison parses both sides as timezone-aware datetimes.
"""


def test_snapshot_stored_in_utc(broker, store):
    """K-1: Snapshot timestamp must be stored in UTC (ending with Z), not with ET offset."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from atlas.record.reconcile import snapshot

    # Set broker clock to ET timezone
    monday_1500_et = datetime(2026, 9, 22, 15, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker.set_clock(monday_1500_et, is_open=False)
    broker.cash = 2000.0

    snapshot(store, broker)

    # Read snapshot from store
    snap = store._conn.execute("SELECT taken_at FROM snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()
    taken_at_str = snap[0]

    # Must end with Z (UTC), not -04:00 (ET offset)
    assert taken_at_str.endswith("Z"), \
        f"Snapshot timestamp must be stored in UTC (ending with Z per GLOSSARY), got: {taken_at_str}"
    assert "-04:00" not in taken_at_str, \
        f"Snapshot timestamp must not contain ET offset, got: {taken_at_str}"


def test_fill_before_et_snapshot_not_counted_as_since(broker, store):
    """K-1: Fill BEFORE ET-offset snapshot must not be counted as 'since snapshot'.

    Scenario from Actions run 35796330928:
    - Snapshot at 15:13:37 ET (stored with -04:00 offset before K-1)
    - Fill at 15:01:41 ET (stored as UTC with Z)
    - String compare "19:01:41Z" > "19:13:37-04:00" incorrectly treated fill as AFTER snapshot
    - Datetime compare correctly identifies fill as BEFORE snapshot
    """
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from atlas.record.reconcile import snapshot, reconcile, pull_facts

    # Monday 15:13:37 ET (snapshot time from Actions run 35796330928)
    monday_1513_et = datetime(2026, 9, 22, 15, 13, 37, tzinfo=ZoneInfo("America/New_York"))

    # Fill time: 12 minutes BEFORE snapshot (15:01:33 ET)
    fill_time_et = monday_1513_et - timedelta(minutes=12, seconds=4)

    # Set broker clock to fill time and inject the fill
    broker.set_clock(fill_time_et, is_open=False)
    broker.cash = 2000.0
    broker.prices = {"SPY": 500.0}
    broker.inject_external_fill("SPY", "sell", 0.02, 500.0)

    # Sync the fill to the store
    pull_facts(store, broker)

    # Now advance clock to snapshot time and take snapshot
    broker.set_clock(monday_1513_et, is_open=False)
    snapshot(store, broker)

    # Reconcile should NOT count this fill as "since snapshot" (it's BEFORE)
    rep = reconcile(store, broker)

    assert rep.facts["fills_since_snapshot"] == 0, \
        f"Fill at {fill_time_et} (12 min before snapshot at {monday_1513_et}) must not count " \
        f"as 'since snapshot'. Got fills_since_snapshot={rep.facts['fills_since_snapshot']}. " \
        f"This was the Actions run 35796330928 bug: string compare of mixed offsets."


def test_fill_after_snapshot_is_counted(broker, store):
    """K-1: Fill 1 second AFTER snapshot must be counted as 'since snapshot'."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from atlas.record.reconcile import snapshot, reconcile, pull_facts

    monday_1500_et = datetime(2026, 9, 22, 15, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker.set_clock(monday_1500_et, is_open=False)
    broker.cash = 2000.0
    broker.prices = {"SPY": 500.0}

    snapshot(store, broker)

    # Fill 1 second after snapshot
    fill_time_et = monday_1500_et + timedelta(seconds=1)
    broker.set_clock(fill_time_et, is_open=False)
    broker.inject_external_fill("SPY", "sell", 0.02, 500.0)

    # Sync the fill to the store
    pull_facts(store, broker)

    rep = reconcile(store, broker)

    assert rep.facts["fills_since_snapshot"] == 1, \
        f"Fill 1 second after snapshot must count as 'since snapshot', " \
        f"got: {rep.facts['fills_since_snapshot']}"
