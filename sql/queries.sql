-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- Tables: flow_steps (the login flow per trigger) and login_sessions (one row per error/SIM/device event).

-- name: funnel_by_trigger
-- How many sessions reach each step, and the pass rate from the step before.
WITH reached AS (
  SELECT f.trigger, f.step_order, f.step, f.kind, f.in_recovery,
         COUNT(s.session_id) AS sessions
  FROM flow_steps f
  LEFT JOIN login_sessions s ON s.trigger = f.trigger AND s.last_step_order >= f.step_order
  GROUP BY f.trigger, f.step_order, f.step, f.kind, f.in_recovery
)
SELECT trigger, step_order, step, kind, in_recovery, sessions,
       ROUND(100.0 * sessions / FIRST_VALUE(sessions) OVER w, 1) AS pct_of_start,
       ROUND(sessions::numeric / NULLIF(LAG(sessions) OVER w, 0), 4) AS pass_rate
FROM reached
WINDOW w AS (PARTITION BY trigger ORDER BY step_order)
ORDER BY trigger, step_order;

-- name: biggest_drop
-- The step where each trigger loses the most sessions.
WITH reached AS (
  SELECT f.trigger, f.step_order, f.step, COUNT(s.session_id) AS sessions
  FROM flow_steps f
  LEFT JOIN login_sessions s ON s.trigger = f.trigger AND s.last_step_order >= f.step_order
  GROUP BY f.trigger, f.step_order, f.step
), drops AS (
  SELECT trigger, step, LAG(sessions) OVER (PARTITION BY trigger ORDER BY step_order) - sessions AS lost
  FROM reached
)
SELECT trigger, step, lost, rank
FROM (SELECT *, RANK() OVER (PARTITION BY trigger ORDER BY lost DESC) AS rank FROM drops WHERE lost IS NOT NULL) r
WHERE rank = 1
ORDER BY lost DESC;

-- name: outcomes_by_trigger
-- Same-session and 14-day login completion, and support contacts per 1,000 events.
SELECT trigger,
       COUNT(*) AS events,
       ROUND(100.0 * AVG(logged_in), 1) AS same_session_pct,
       ROUND(100.0 * AVG(logged_in_14d), 1) AS within_14d_pct,
       ROUND(1000.0 * AVG(support_contact_14d), 0) AS support_per_1000,
       ROUND(AVG(support_contact_14d) FILTER (WHERE logged_in = 0), 4) AS support_rate_if_abandoned
FROM login_sessions
GROUP BY trigger
ORDER BY events DESC;

-- name: recovery_projection
-- Projected same-session completion if the recovery card skips the "restart" steps and keeps every other step
-- at today's pass rate. An upper bound: it assumes the card loses nobody the restart steps lost.
WITH reached AS (
  SELECT f.trigger, f.step_order, f.in_recovery, COUNT(s.session_id) AS sessions
  FROM flow_steps f
  LEFT JOIN login_sessions s ON s.trigger = f.trigger AND s.last_step_order >= f.step_order
  GROUP BY f.trigger, f.step_order, f.in_recovery
), rates AS (
  SELECT trigger, step_order, in_recovery, sessions,
         sessions::numeric / NULLIF(LAG(sessions) OVER (PARTITION BY trigger ORDER BY step_order), 0) AS pass_rate
  FROM reached
)
SELECT trigger,
       ROUND(100.0 * MIN(sessions) / MAX(sessions), 1) AS today_pct,
       ROUND(100.0 * CASE WHEN MIN(pass_rate) FILTER (WHERE in_recovery = 1) = 0 THEN 0
                          ELSE EXP(SUM(LN(NULLIF(pass_rate, 0))) FILTER (WHERE in_recovery = 1)) END, 1) AS projected_pct
FROM rates
GROUP BY trigger
ORDER BY trigger;
