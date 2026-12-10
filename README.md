# Resume the login, don't restart registration: a recovery card for SIM and device checks

An independent project on **HDFC Bank**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by HDFC Bank.

**Live prototype:** https://hdfc-bank-one-tap-login-recovery-in.vercel.app  ·  **Deck:** [report/report.pdf](report/report.pdf)

> Synthetic data: 6,000 sample login events generated to a fixed seed, shaped to public reviews. Findings are
> illustrative, not the bank's real numbers.

## Problem

Returning customers whose login stops at a SIM-change check, a new-device check or a generic system error get a
screen that does not say what happened, and after a SIM change they are sent back to full registration.

- Login issues appear in 15% of [App Vulture's 100-review sample](https://appvulture.com/apps/hdfc-bank-app-early-access-android/)
  of the app (28 Oct 2026). Reviewers describe repeated "system" errors and redoing full registration when the
  app detects a different SIM ([Google Play](https://play.google.com/store/apps/details?id=com.hdfcbank.android.now)).
- In [Quash's analysis of 13,800 reviews](https://quashbugs.com/release-health/hdfc-bank-mobilebanking), 24% of
  bug reports hit high-stakes flows: payments, login and data.
- Login is the door to everything else: the bank reports 98% of financial transactions on digital channels and
  over 60 million registered app customers
  ([Express Computer](https://www.expresscomputer.in/news/inside-hdfc-banks-big-ai-bet-why-indias-largest-private-lender-is-betting-on-infrastructure-over-features/136895/);
  [Q4 FY26 call](https://www.roic.ai/quote/BSE-HDFCBANK/transcripts/2026-year/4-quarter)).

## The customer

A returning customer who wants to do one thing, say pay a credit card bill. They changed their SIM last week.

1. They open the app and log in as usual.
2. The app spots the new SIM and stops them with an error.
3. The screen says nothing they can act on. One reviewer, about a generic error: "Every time I try to log in to
   manage my credit card, I am repeatedly greeted with the same error: 'It's not you, it's the system. We are
   unable to proceed at the moment.'" ([Google Play review, 5 Sep 2026](https://play.google.com/store/apps/details?id=com.hdfcbank.android.now))
4. The only way forward is to register again from the start: customer ID, OTP, SIM link, MPIN.
5. Many stop here. They call, visit a branch, or try again another day.

The same pattern shows up in a different block: "while opening the app it says risky app detected and force me
to close the app. But it does not say which app it is talking about and what to uninstall"
([AppBrain, 28 Nov 2026](https://www.AppBrain.com/app/hdfc-bank-app-invite-only/com.hdfcbank.android.now)).
The customer can accept a check. What they can't work out is what happened and what is left to do.

## Product thinking

- **Why this first:** login sits in front of every other journey, and the fix does not touch the security checks
  themselves, only the words on the screen and where the flow restarts. That makes it cheap to ship and easy to
  get past risk review.
- **Success metric:** same-session login completion after a SIM, device or system-error event.
- **Guardrail:** fraud flags and completion of every verification step stay flat. No step is removed; a test
  (`test_recovery_keeps_every_security_step`) checks the card's flow keeps all of them.
- **Smallest version worth shipping:** one card replacing the error screen: a one-line reason, a checklist of the
  steps still needed with a progress meter, and progress kept if the customer leaves.
- **Trade-off:** the first screen gets longer (a reason and a checklist instead of one line). I accept that,
  because a short screen that leads to a full restart costs more time than a longer one that skips two steps.
- **What to test next:** whether the plain reason alone (no skipped steps) lifts system-error completion. That
  is the part the funnel can't size.

## Business questions

- Where do customers drop off after a SIM, device or system-error event?
- How many more would finish logging in the same session if the app skipped the steps they already passed?
- How many support contacts would that avoid?
- How big an A/B test would show it?

## Findings

All from the synthetic sample (6,000 events, Sep to Nov 2026).

1. **37.8% of SIM and device events end in a login in the same session.** New SIM 36.3%, new device 39.4%,
   system error 33.4%.
2. **71.8% of the lost SIM and device logins are lost at the two repeated steps** (starting registration again
   and re-entering the customer ID), not at the security checks.
3. **Skipping the repeated steps lifts SIM/device completion to at most 68.2%.** That is +304 logins per 1,000
   events, and about 102 fewer support contacts per 1,000 at today's contact rate among abandoned sessions. It is
   an upper bound: it assumes the card loses nobody at the steps it skips.
4. **System errors have no step to skip,** so the funnel projects no lift (33.4% stays 33.4%). Only the A/B test
   can size the clearer message there.
5. **1,510 events per arm** detect a 5-point lift from 37.8% (alpha 0.05, power 0.8).

## Recommendations

1. **Replace the SIM/device error screen with the recovery card.** Owner: mobile app product team, with the risk
   team signing off the copy. Expected impact: same-session login after SIM/device checks up from 37.8% towards
   the 68.2% upper bound in this sample. Test: 50/50 A/B on events that hit the check, at least 2 weeks and 1,510
   events per arm; ship if completion rises and fraud flags and verification completion hold.
2. **Track the login-recovery funnel as one number.** Owner: Business Intelligence Unit, alongside its existing
   MIS and scorecards. Map the real login events to `flow_steps` and run the four queries in `sql/queries.sql`.
   Test: check the real funnel against this sample before quoting any lift.
3. **Use the card's plain reason on system errors too, and measure it separately.** Owner: mobile app product
   team. Expected impact: unknown until tested; the funnel can't size it. Test: the same A/B, read by trigger.

## SQL queries

| Query | Purpose | Rows |
|---|---|---|
| `funnel_by_trigger` | Sessions reaching each step per trigger, share of start, pass rate from the step before (`FIRST_VALUE`, `LAG`) | 17 |
| `biggest_drop` | The step where each trigger loses the most sessions (`RANK`) | 3 |
| `outcomes_by_trigger` | Same-session and 14-day login, support contacts per 1,000, contact rate among abandoned sessions | 3 |
| `recovery_projection` | Today's completion vs the projection with the repeated steps skipped (product of the remaining pass rates) | 3 |

`analysis.py` computes the same projection in pandas from the CSVs; `test_sql_projection_matches_pandas` checks
the two agree.

## Walkthrough

1. Open the prototype. "New SIM" and "Recovery card" are selected.
2. The phone shows "Let's get you back in", the reason ("We noticed a new SIM..."), a meter at 1 of 4 done, and
   the checklist with the customer ID and password already done.
3. Click "Verify with OTP", then "Link this SIM", then "Set MPIN". The meter fills and the card says you're
   logged in.
4. Click "Close the app and come back" midway: the card keeps your progress and says it picked up where you
   left off.
5. Switch to "Today" to see the current-style error with "Register again".
6. On the right, the funnel shows where new-SIM logins drop today; the light bars are the steps the card skips.
   Same-session login reads 36.3% today and 67.4% with the card.
7. Move "Restart drop-off the card wins back" from 100% down to 0%: the projection falls back to today's number.
8. Pick "System error": the slider turns off, because there is no step to skip.

## Tested with

The three scenarios from PLAN.md, each a small hand-made dataset unlike the main data (`tests/test_project.py`):

| Scenario | Expected | Result |
|---|---|---|
| Everyone completes every step | today = projected = 100% | passed |
| 100 new-SIM sessions, 50 quit at the restart step, 50 finish | today 50%, projected 100% | passed |
| System-error sessions only | projected = today (50%) | passed |

Also tested: the data reproduces from the seed, every query returns rows on Neon, SQL and pandas agree, and the
recovery flow keeps every verification step.

## How I used AI

Claude (an AI assistant) drafted the data generator, the SQL, the pandas cross-check, the prototype and the deck
from the research notes. I checked the funnel by hand against the query output and made the SQL and pandas
projections agree through a test. One correction: the first version of the projection returned a blank result
when a trigger had no events, which the system-error test scenario caught; it now skips empty triggers.

## Decisions

- **Product track, synthetic funnel.** Login events are internal to the bank, so the funnel runs on synthetic
  events and the problem size comes from public review analyses.
- **The flow is my reading of the reviews.** I assumed a SIM or device check restarts registration from
  "start again" and "customer ID", then OTP, SIM link or debit card check, and MPIN. All pass rates are
  assumptions in `generate_dataset.py`.
- **Upper bound as the headline, with a slider.** The projection assumes the card loses nobody at the skipped
  steps. The prototype slider lets a reader lower that.
- **No support-cost figure in rupees.** RESEARCH.md has no cost per call, so I report contacts avoided, not money.
- **Reviewer names left out** of the deck and prototype; quotes are cited by store and date.
- **No AI in v1.** Recovery copy must be exact and approved; a support-assistant answer is listed as a later step.

## Limitations

- Synthetic data: the funnel shape comes from my assumed pass rates, so the 71.8% and 68.2% show the method,
  not the bank's numbers.
- No phone walk-through: the journey is drawn from reviews in RESEARCH.md, not from captured screens, and the
  "Today" screen copy for SIM and device checks is my reconstruction.
- The 68.2% is an upper bound; the real lift could be much smaller.
- The 15% comes from a 100-review sample, and store reviewers skew towards unhappy customers.
- Support contacts per abandoned session are an assumption, not a measured rate.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed)
python helpers.py               # loads the CSVs into Postgres and runs every query in sql/queries.sql
python analysis.py              # the projection, headline numbers and A/B sample size
python -m pytest -q
```
