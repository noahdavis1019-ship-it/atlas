"""Catalyst events: (symbol, session) pairs worth studying.

An event is decided with information available at the open of its session:
the open price vs the prior close (gap), and headlines published between the
prior close and the open. Full-day volume is NOT used to select events; it is
only known at the close, and using it would select on the outcome.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import config, news as newsmod

NY = "America/New_York"


def session_of_news(news: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Assign each (symbol, headline) to the session it can affect, and when.

    news columns: symbol, t (tz NY), headline.  sessions: sorted session dates (naive midnight).
    Adds: session (naive date), when in {"preopen", "intraday"}.
      t before 09:30 on a session day  -> that session, preopen
      t 09:30-16:00 on a session day   -> that session, intraday
      t at/after 16:00, or non-session -> next session, preopen
    """
    if news.empty:
        return news.assign(session=pd.Series(dtype="datetime64[ns]"), when=pd.Series(dtype=object))
    t = news["t"].dt.tz_convert(NY)
    day = t.dt.tz_localize(None).dt.normalize()
    minutes = t.dt.hour * 60 + t.dt.minute
    sess = sessions.values
    pos = np.searchsorted(sess, day.values)  # first session >= day
    is_session_day = (pos < len(sess)) & (sess[np.minimum(pos, len(sess) - 1)] == day.values)
    before_open = minutes < 9 * 60 + 30
    before_close = minutes < 16 * 60
    same_day = is_session_day & before_close
    idx = np.where(same_day, pos, np.where(is_session_day, pos + 1, pos))
    valid = idx < len(sess)
    out = news.loc[valid].copy()
    out["session"] = sess[idx[valid]]
    out["when"] = np.where((is_session_day & before_open)[valid] | (~same_day)[valid], "preopen", "intraday")
    return out


def detect(daily: pd.DataFrame, news: pd.DataFrame) -> pd.DataFrame:
    """daily: symbol, date (naive), o,h,l,c,v.  news: symbol, t, headline.

    Returns one row per event: symbol, date, prev_date, prev_c, open, gap_pct,
    gap_dir, news_cat, news_n, intraday_news_n.
    """
    d = daily.sort_values(["symbol", "date"]).copy()
    g = d.groupby("symbol", sort=False)
    d["prev_date"] = g["date"].shift(1)
    d["prev_c"] = g["c"].shift(1)
    d = d.dropna(subset=["prev_c"])
    d["gap_pct"] = d["o"] / d["prev_c"] - 1.0
    d["gap_dir"] = np.sign(d["gap_pct"]).astype(int)

    sessions = pd.DatetimeIndex(sorted(daily["date"].unique()))
    tagged = session_of_news(news, sessions)
    if not tagged.empty:
        tagged["cat"] = tagged["headline"].map(newsmod.classify)
        pre = tagged[tagged["when"] == "preopen"]
        agg = (pre.groupby(["symbol", "session"])["headline"]
               .apply(lambda hs: newsmod.summarize(hs)).reset_index())
        agg["news_cat"] = agg["headline"].map(lambda x: x[0])
        agg["news_n"] = agg["headline"].map(lambda x: x[1])
        agg = agg.drop(columns="headline").rename(columns={"session": "date"})
        intra = (tagged[tagged["when"] == "intraday"].groupby(["symbol", "session"]).size()
                 .rename("intraday_news_n").reset_index().rename(columns={"session": "date"}))
        d = d.merge(agg, on=["symbol", "date"], how="left").merge(intra, on=["symbol", "date"], how="left")
    else:
        d["news_cat"], d["news_n"], d["intraday_news_n"] = "none", 0, 0
    d["news_cat"] = d["news_cat"].fillna("none")
    d["news_n"] = d["news_n"].fillna(0).astype(int)
    d["intraday_news_n"] = d["intraday_news_n"].fillna(0).astype(int)

    is_gap = d["gap_pct"].abs() >= config.GAP_MIN
    is_news = d["news_cat"].isin(config.NEWS_ONLY_CATEGORIES)
    ev = d[is_gap | (is_news & config.NEWS_ONLY_EVENTS)].rename(columns={"o": "open"})
    return ev[["symbol", "date", "prev_date", "prev_c", "open", "gap_pct", "gap_dir",
               "news_cat", "news_n", "intraday_news_n"]].reset_index(drop=True)
