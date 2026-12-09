# Plan

## Who uses it at the company

The mobile app product manager who owns login, and the digital servicing team that pays for every failed login
as a call or branch visit. The Business Intelligence Unit (Finance) would own the login-funnel number on its
scorecards.

## The one question

When a returning customer's login stops at a system error or a SIM/device check, where do they drop off today,
and how many more would finish logging in the same session if the app resumed the steps still needed instead of
restarting registration?

## Data model (synthetic, labelled as such)

- `flow_steps.csv`: the login flow per trigger (`system_error`, `new_sim`, `new_device`). One row per step:
  `trigger, step_order, step, kind, in_recovery`. `kind` is `start`, `restart` (a step the customer already
  passed before the check fired), `security` (a verification step) or `done`. `in_recovery` = 1 if the step is
  still in the recovery-card flow. The recovery flow drops only `restart` steps; every `security` step stays.
- `login_sessions.csv`: one row per error/SIM/device event, Sep–Nov 2026, fixed seed. `session_id, started_on,
  trigger, last_step_order, logged_in, logged_in_14d, support_contact_14d`.

The flow is my reading of the reviews in RESEARCH.md ("having to redo full registration when the app detects a
different SIM"), not the bank's real flow. Pass rates per step are assumptions, set in `generate_dataset.py`.

## Analysis

- SQL (`sql/queries.sql`): funnel per trigger with step pass rates (LAG), the biggest drop per trigger (RANK),
  same-session and 14-day outcomes plus support contacts per 1,000 events, and the projected completion if the
  restart steps go (product of the pass rates of the steps that stay).
- Python (`analysis.py`): the same projection in pandas from the CSVs (a cross-check on the SQL), the extra logins
  and avoided support contacts per 1,000 events, and the funnel chart for the deck.

## Prototype screen

One screen. Left: a phone mock of the login error screen, three triggers (system error, new SIM, new device),
switch between "Today" and "Recovery card". The recovery card says what happened in plain words, lists only the
steps still needed as a checklist with progress, and the main button completes the next step. Right: today's
funnel for the chosen trigger from the data, and today's vs projected same-session completion, with a slider for
how much of the restart drop-off the card actually removes (100% = upper bound).

## Three test scenarios (different from the main data)

1. Everyone completes every step: projection = today = 100%, lift 0.
2. 100 new-SIM sessions, 50 quit at the restart step, the other 50 finish: today 50%, projected 100%.
3. System-error sessions only: no restart steps, so projection = today (the lift there needs the A/B test).

## Headline number

Same-session login completion after a SIM or device check: today vs projected with the recovery card (upper
bound from the funnel), from `analysis.py`.
