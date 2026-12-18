# Event desk: options pre-registrations (2026-12-18)

These are written before any options data is read or any code is written. Each test is fixed
below:

- structure
- entry and exit
- sizing
- the bar it must clear
- my prior

No parameter here may change after the first look at the data. A change makes a new,
separately counted test.

## Common rules

- **Windows.** The desk windows apply. Discovery is 2024-01-02..2025-06-30, followed by
  validation and holdout as in `config.py`, each used once. QC chains for 2023 may be used as
  an extra pre-discovery check only, labelled as such. Noah counts only the last ~4 years, so
  nothing before 2023 is used.
- **Universe.** Names with listed weekly options and at least $20M ADV20, price at least $10,
  measured on the entry date.
- **Fills.** Enter at the mid plus 25% of the bid-ask spread against us, on every leg, and exit
  the same way. Commission is $0.65 per contract per side.
  - Skip the trade if any leg has no bid.
  - Skip the trade if any leg's spread is wider than 20% of its mid. This is a tradeability
    filter, set now.
- **Sizing (measurement only).** Each trade's P&L is reported as a percentage of its maximum
  loss, or of premium paid for debits. So every trade risks 1 unit and results are comparable
  across names.
- **Statistics.** Clustered by calendar week, because earnings seasons cluster.
- **Bar for every test.**
  - In discovery: n >= 80 trades, mean return on risk > 0, t_week >= 2.0, the same sign with
    2025-03/04 excluded, and both halves of discovery positive.
  - Plus the matched control: the same structure on all events of that kind with no
    conditioning signal. The difference must have t >= 2. A conditioning that only repeats the
    unconditional variance risk premium is not new.

## 1. Earnings: implied vs own-history realized move

- **Events.** earn_8k == 1 (8-K Item 2.02 accepted between the prior close and the open). This
  covers both reporting times:
  - BMO (before the open): the entry is the prior close.
  - AMC (after the close): the entry is the same day's close.
  - The decision time is always the last close before the results are public.
- **Signal.**
  - IM = ATM straddle mid (nearest expiry after the event) / spot, at the decision close.
  - HM = mean of the name's last 8 absolute earnings moves, from the close before to the close
    after, measured from bars. A name with fewer than 8 past events is skipped.
  - R = IM / HM.
- **Rich case, R >= 1.25 (the options price more move than the name has delivered).**
  - (a) Sell an iron condor. Short strikes are the listed strikes nearest spot ± IM. Long
    wings are at spot ± 1.6 x IM. Same expiry. Exit at the first post-event close (mark at
    mid ± 25% of the spread). Do not hold to expiry.
  - (b) Long ATM calendar. Sell the front (event) expiry and buy the next monthly, same
    strike. Same entry and exit.
- **Cheap case, R <= 0.8.**
  - (c) Long ATM straddle, same expiry. Exit at the first post-event close.
- **Prior.**
  - (a) is positive. This is the well-known earnings variance premium; the new part is
    conditioning on the name's own history.
  - (a)'s edge over the unconditional iron condor is small. I expect t vs control below 2, and
    say so now.
  - (b) is about flat after four legs of spread.
  - (c) is negative, because cheap-looking straddles still lose to IV crush. I expect a dead
    end.

## 2. SPY/QQQ around CPI and FOMC

- **Events.**
  - CPI and NFP: macro_calendar.csv rows with time_et 08:30. Decision at the prior close,
    using options expiring on the event day (0DTE/1DTE).
  - FOMC: decision at 13:30 ET on the statement day, options expiring that day, exit at 15:55
    ET.
- **Measure.** Realized/implied = |exit price − decision price| / straddle mid at decision.
- **Structures, fixed now.** One test per direction, both reported.
  - (a) Short iron butterfly. Short ATM straddle, long wings at ± 2 x implied.
  - (b) Long ATM straddle (debit, defined risk).
- **Power.** Discovery holds about 18 CPI, 18 NFP and 12 FOMC days per underlying. Pooled over
  SPY and QQQ that is about 96 trades, but the two underlyings move together, so the effective
  n is close to 48.
  - The bar's n >= 80 is counted in days times underlyings. t is clustered by event day, not
    by week.
  - I expect this to be underpowered. 2023 from QC is a labelled extra check, not discovery.
- **Prior.** Index event straddles are on average slightly overpriced, so (a) is weakly
  positive and (b) negative. FOMC afternoon straddles are the most likely to be underpriced.
  Low confidence; I expect "not significant".

## 3. My idea: express the desk's gap-up fade with a bear call spread

- **Why options-only.** The non-earnings gap-up fade (`B-dopen-d5.F.1` family, holdout_pass) is
  the desk's best edge. Noah cannot short shares. At a gap-up open, call IV is bid by the same
  attention buying that causes the overshoot. A bear call spread sold at the open is paid
  twice: by the price fade and by the IV of the attention-bid calls coming back down.
- **Events.** Gap-ups of 3% or more, earn_8k == 0, from the bias table, in the liquid
  universe above.
- **Structure.**
  - Sell the call nearest 1 x ATR above the open; buy the call 2 x ATR above the open.
  - Use the first weekly expiry at least 5 sessions out.
  - Enter at 09:45 ET, once option quotes have settled after the open. Exit at the d5 close,
    the same hold as F.1.
- **Bar.** The common bar.
- **Control.** The same spread on random liquid non-event days with no gap. It must beat the
  control by t >= 2, so the edge is the fade plus the IV give-back, not a generic short-call
  premium.
- **Prior.**
  - Positive but small. The stock leg of F.1 in liquid names is about +50–100 bps over 5 days.
  - The spread's return on risk depends on how much call IV is lifted at the gap. That part is
    unknown, and it is the point of the test.
  - The main risk: in liquid names the fade is weak (see the liquid offering numbers), and the
    short call loses big on the minority of gap-ups that keep running.

## Order of work

Each step starts only after the head of desk approves this file.

1. Build an option quote extract (bid/ask by strike, expiry and time) for the events in 1–3.
   Alpaca covers 2024+. QC covers 2022–2026.
2. Run discovery for 1(a), 1(b), 1(c), 2(a), 2(b) and 3. That is 6 tests plus their controls,
   all reported.
3. Nothing goes to validation without `review --approve`.
