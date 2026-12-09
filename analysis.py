"""Sizing in pandas, straight from data/*.csv: today's same-session login completion per trigger, and the
projection if the recovery card skips the restart steps (an upper bound). Cross-checks the SQL in
sql/queries.sql (tests compare the two). Run: python analysis.py"""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"


def funnel(sessions: pd.DataFrame, flow: pd.DataFrame) -> pd.DataFrame:
    """Sessions reaching each step, and the pass rate from the step before."""
    rows = []
    for f in flow.sort_values(["trigger", "step_order"]).itertuples():
        s = sessions[sessions.trigger == f.trigger]
        rows.append({**f._asdict(), "sessions": int((s.last_step_order >= f.step_order).sum())})
    out = pd.DataFrame(rows).drop(columns="Index")
    prev = out.groupby("trigger").sessions.shift()
    out["pass_rate"] = out.sessions / prev.where(prev > 0)
    return out


def project(sessions: pd.DataFrame, flow: pd.DataFrame) -> pd.DataFrame:
    """today_pct and projected_pct per trigger. Projected = product of the pass rates of the steps that stay."""
    f = funnel(sessions, flow)
    out = []
    for trigger, g in f.groupby("trigger"):
        if g.sessions.iloc[0] == 0:  # no events for this trigger: nothing to size
            continue
        kept = g[(g.in_recovery == 1) & g.pass_rate.notna()].pass_rate
        out.append({"trigger": trigger, "events": int(g.sessions.iloc[0]),
                    "today_pct": round(100 * g.sessions.iloc[-1] / g.sessions.iloc[0], 1),
                    "projected_pct": round(100 * kept.prod(), 1)})
    return pd.DataFrame(out)


def headline(sessions: pd.DataFrame, flow: pd.DataFrame) -> dict:
    """SIM and device events together: completion today vs projected, and per 1,000 events the extra logins and
    the support contacts avoided (extra logins x today's support rate among abandoned sessions)."""
    p = project(sessions, flow)
    p = p[p.trigger.isin(["new_sim", "new_device"])]
    today = (p.today_pct * p.events).sum() / p.events.sum()
    projected = (p.projected_pct * p.events).sum() / p.events.sum()
    s = sessions[sessions.trigger.isin(p.trigger)]
    support_rate = s[s.logged_in == 0].support_contact_14d.mean()
    f = funnel(s, flow[flow.trigger.isin(p.trigger)])
    lost = f.groupby("trigger").sessions.shift() - f.sessions
    restart_share = lost[f.kind == "restart"].sum() / lost.sum()
    today, projected, support_rate = float(today), float(projected), float(support_rate)
    extra = 10 * (projected - today)
    return {"today_pct": round(today, 1), "projected_pct": round(projected, 1),
            "restart_share_of_drop_pct": round(100 * float(restart_share), 1),
            "extra_logins_per_1000": round(extra), "support_avoided_per_1000": round(extra * support_rate)}


def sample_per_arm(base_pct: float, lift_pp: float) -> int:
    """Events per arm to detect base -> base + lift (two-sided alpha 0.05, power 0.8, two proportions)."""
    p1, p2 = base_pct / 100, (base_pct + lift_pp) / 100
    z_a, z_b = 1.96, 0.8416
    pbar = (p1 + p2) / 2
    n = (z_a * (2 * pbar * (1 - pbar)) ** 0.5 + z_b * (p1 * (1 - p1) + p2 * (1 - p2)) ** 0.5) ** 2 / (p2 - p1) ** 2
    return int(n) + 1


def load():
    return pd.read_csv(DATA / "login_sessions.csv"), pd.read_csv(DATA / "flow_steps.csv")


if __name__ == "__main__":
    sessions, flow = load()
    print(project(sessions, flow).to_string(index=False))
    h = headline(sessions, flow)
    print(h)
    print("events per arm to detect +5 points:", sample_per_arm(h["today_pct"], 5))
