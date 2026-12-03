---
name: loss-ratio-analysis
description: How the actuarial department analyses a loss ratio or an A/E, and explains a Drift. Read it for any open question such as "why is the loss ratio up", "explain the drift" or "where is the A/E coming from".
---

# Loss ratio analysis

An open question about performance has no single right number. Work it **step by step, with the user**:

- Do one step at a time. Show its result: a small table, then two or three sentences.
- End each step with **one** question for the user, and give your recommended answer. For example:
  "Q: Shall we split 2026 by destination region next? Recommended: yes, the Frequency gap is where the A/E moves."
- Then stop and wait. Do not run the next step before the user answers.
- If the user says "go on" or accepts the recommendation, take the next step.

A fully specified question ("the 2026 A/E for the Caribbean") is not an analysis: answer it directly, as RULES.md says.

Use the definitions in RULES.md and the Business glossary. All data is as at the Valuation date, 2026-09-30.

## Step 1: Frame

Agree on what is analysed before you query anything.

- The metric: Loss ratio (on Commercial premium) or A/E (on Pure premium). If the user says "loss ratio" and means pricing adequacy, ask which one.
- The Underwriting years, and whether they are compared with each other or with the Pricing basis.
- Actual means Ultimate: Incurred plus IBNR. Say how you will get IBNR, or that you can't.

Ask the user to confirm the frame.

## Step 2: Headline by Underwriting year

One row per Underwriting year: Earned premium, Incurred, Ultimate, the ratio, and its A/E band.

- Flag every immature year: a large share of its policies has not departed, or departed only recently. Its Incurred is far from Ultimate.
- Do not invent a development pattern. If you have no Development factors, say so, show the year on Incurred, and mark the ratio as a lower bound. Choosing how an immature year develops is Expert judgment: the user decides.

Ask which year to dig into, recommending the one that moves most.

## Step 3: Frequency x Severity

For the chosen year, split the ratio into its two drivers, actual next to expected:

| | Actual | Expected | A/E |
|---|---|---|---|
| Frequency (Ultimate claims per earned Policy) | | | |
| Severity (Ultimate losses per Ultimate claim) | | | |

A/E of the ratio is about the product of the two. Say which driver explains the gap.

Ask whether to split that driver further, recommending the destination split.

## Step 4: Where it comes from

Split the moving driver, one dimension per step, in this order:

1. Destination region.
2. Segment.
3. Product (Hotel or Flight).

Show earned Policies next to each figure: a high A/E on a thin cell is noise until shown otherwise. Stop splitting when one cell explains most of the gap.

## Step 5: Conclude

- **Drift or noise**: is the gap lasting (it shows across months and years) and large next to the cell's size?
- **What it is not**: an immature year, a one-off event, or a mix change.
- **What needs Expert judgment**: development of immature years, any loading for a known event, and whether to change the Pricing basis.

End with the open decisions for the user, each with your recommendation.
