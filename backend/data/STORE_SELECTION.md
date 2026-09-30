# Store Selection (MFG-734)

Two Rossmann stores chosen for the demo, each with a competitor opening that causes a clear,
dated demand shift. The agentic and static forecasts will be compared around these events.

## Selected stores

| Store | Competitor opens | Weeks before / after | Avg weekly sales before → after | Change |
|---|---|---|---|---|
| **882** | Apr 2013 | 12 / 115 | 55,237 → 35,986 | −34.9% |
| **685** | Nov 2013 | 42 / 86 | 47,819 → 33,642 | −29.6% |

**Backup:** store 1086 (Nov 2013, 42 / 86 weeks, −29.9%). Near-identical profile to 685.

Promo share is stable before and after for all three (~0.45), so promotions don't explain the shift.
None of them have data gaps.

## Why these two

- **882:** sharpest step of all candidates, exactly at the opening, and a flat new level afterwards.
  Clearest visual story.
- **685:** a similar-size drop with 42 weeks of history before the event, enough to train a
  credible baseline.

## Caveats for Phase 2

- **882 has only 12 weeks before the event.** The static baseline will be trained on ~3 months
  with no seasonality.
- **685's shift overlaps the Christmas season.** The new level becomes obvious after the holiday
  peak, so detection lag will be harder to measure cleanly. Sales never recover to the 2013 level,
  including the following Christmas, which supports a real shift.
- **Competitor dates are month-level only.** The opening month is excluded from both windows.
- **The ranking alone isn't enough.** Some high-ranked stores (e.g. 905) start declining months
  before the recorded opening. Always check the plot.

## Method

Candidates: 180 stores with a competitor opening inside the data range (Jan 2013 – Jul 2015),
162 of them with at least 8 complete weeks on each side. Ranked by absolute percent change in
average weekly sales; direction was not assumed.

- Weeks are complete Monday–Sunday weeks. Partial weeks and weeks with no open days are dropped.
- "Before" ends at the 1st of the opening month; "after" starts the following month.

Reproduce (from `backend/`, with the raw data in `data/raw/`; see `data/README.md`):

```bash
uv run --group analysis python -m scripts.select_stores --top 5
```

Outputs `data/outputs/candidates.csv` and one plot per top store (gitignored).
