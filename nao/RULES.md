# RULES.md

## Business overview

**Product**: Compass Assistance sells travel insurance alongside hotel and flight bookings. Each **Booking** holds one or two **Policies**: a Hotel cover, a Flight cover, or both. Cover starts at purchase (cancellation) and runs through the trip (interruption) until the return date.

**Business model**: customers pay the **commercial premium** (gross premium). The **pure premium** is the expected loss on the **Pricing basis** (the 2025 pricing GLM, `pricing_coefficients`). The actuarial team tracks performance by **Underwriting year**: earned premium, claims developed to Ultimate, loss ratio and A/E.

## Definitions and metrics

- Every business term (Earned premium, Ultimate, A/E, Drift...) is defined in `docs/glossary.md`. Read it before you
  compute a metric, and use its definition, not your own.
- Every metric comes from the **Metric layer**: the `metric_*` views and tables, catalogued in `metric_definitions`
  (one row per metric: its source view and SQL expression). Query them; never rebuild a metric from the base tables.
  - Premium and policies: `metric_policies` (`earned_share`, `underwriting_year`).
  - Claims developed to Ultimate, A/E, Loss ratio, Frequency, Severity: `metric_experience`. Its Development factors
    are the department's Expert judgment; don't invent your own.
  - Leave the hurricane loading (`metric_experience_loaded`) out unless the question says "with loading".

## Date filtering

> Convention: all data is observed at the **Valuation date, 2026-09-30**. "To date", "now", "current", "so far" and "latest" mean the Valuation date, **never today's calendar date**. No purchases or claim reports exist after it.
> **Underwriting year** = `year(bookings.purchase_date)`. Not the departure year.

### Underwriting year

```sql
-- DO
WHERE year(b.purchase_date) = 2026
-- DON'T: departure year is not the Underwriting year
WHERE year(b.departure_date) = 2026
```

### As at the Valuation date ("to date")

```sql
-- DO: prorate to the Valuation date
date_diff('day', b.purchase_date, DATE '2026-09-30')
-- DON'T: today's date is after the data ends
date_diff('day', b.purchase_date, current_date)
```

### Last X months before the Valuation date

```sql
-- Last 3 months of departures, Valuation month included
WHERE b.departure_date >  DATE '2026-09-30' - INTERVAL 3 MONTH
  AND b.departure_date <= DATE '2026-09-30'
```

## How to answer

- A fully specified question ("UY2026 earned premium to date") gets a direct answer: one number, then the assumptions you made. Don't stop to ask.
- An open analysis ("why is the loss ratio up?", "explain the drift") goes step by step with the user. Read the `loss-ratio-analysis` skill first and follow it: one step, one question with your recommended answer, then wait.

## Analysis Process

1. **Understand the question** — metric, Underwriting year or period, breakdown.
2. **Resolve the metric definition first.** If this file doesn't define it, state the definition you use in the answer.
3. **Select tables** — premium and policy counts: `policies` + `bookings`; claims: `claims` + `policies` + `bookings`; by region: add `destinations`.
4. **Check values before filtering** — read the table's `preview.md` or run a `SELECT DISTINCT` before filtering on a category value.
5. **Validate** — count Bookings with `count(DISTINCT booking_id)`; a Booking can hold two Policies.
6. **Answer** — give one headline number, then state the definitions and the Valuation date used.
