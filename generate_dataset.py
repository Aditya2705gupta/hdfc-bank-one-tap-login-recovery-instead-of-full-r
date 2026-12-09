"""SYNTHETIC login-recovery events. Fixed seed, so it reproduces exactly.

Not HDFC Bank data. The flow is my reading of public reviews (RESEARCH.md §2: users "having to redo full
registration when the app detects a different SIM", and repeated "It's not you, it's the system" errors).
Every pass rate and share below is an assumption, chosen to be plausible, and labelled as such in README.

Writes:
  data/flow_steps.csv     the login flow per trigger; in_recovery = 1 if the step stays in the recovery card
  data/login_sessions.csv one row per error / SIM-change / device-change event
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA = Path(__file__).parent / "data"

# (step, kind, assumed pass rate from the previous step). kind: start | restart | retry | security | done.
# "restart" steps are ones the customer already passed before the check fired; the recovery card skips them.
FLOWS = {
    "system_error": [("error_shown", "start", 1.0), ("retried", "retry", 0.70), ("logged_in", "done", 0.48)],
    "new_sim": [("error_shown", "start", 1.0), ("started_registration_again", "restart", 0.62),
                ("customer_id_entered", "restart", 0.86), ("otp_verified", "security", 0.90),
                ("sim_bound", "security", 0.82), ("mpin_set", "security", 0.95), ("logged_in", "done", 0.98)],
    "new_device": [("error_shown", "start", 1.0), ("started_registration_again", "restart", 0.66),
                   ("customer_id_entered", "restart", 0.87), ("otp_verified", "security", 0.90),
                   ("card_verified", "security", 0.80), ("mpin_set", "security", 0.95), ("logged_in", "done", 0.98)],
}
TRIGGER_MIX = {"system_error": 0.45, "new_sim": 0.30, "new_device": 0.25}  # assumption
# Abandoned sessions: share that log in within 14 days, and share that call or visit (assumptions).
LATER_LOGIN, SUPPORT_IF_ABANDONED, SUPPORT_IF_DONE = 0.55, 0.35, 0.03


def generate(rows: int = 6000) -> Path:
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)
    with (DATA / "flow_steps.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["trigger", "step_order", "step", "kind", "in_recovery"])
        for trigger, steps in FLOWS.items():
            for n, (step, kind, _) in enumerate(steps, 1):
                w.writerow([trigger, n, step, kind, int(kind != "restart")])

    out = DATA / "login_sessions.csv"
    start = date(2026, 9, 1)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["session_id", "started_on", "trigger", "last_step_order", "logged_in", "logged_in_14d",
                    "support_contact_14d"])
        for i in range(1, rows + 1):
            trigger = rng.choices(list(TRIGGER_MIX), weights=list(TRIGGER_MIX.values()))[0]
            steps = FLOWS[trigger]
            last = 1
            while last < len(steps) and rng.random() < steps[last][2]:
                last += 1
            done = last == len(steps)
            later = done or rng.random() < LATER_LOGIN
            support = rng.random() < (SUPPORT_IF_DONE if done else SUPPORT_IF_ABANDONED)
            w.writerow([i, start + timedelta(days=rng.randrange(91)), trigger, last, int(done), int(later),
                        int(support)])
    return out


if __name__ == "__main__":
    print(f"wrote {generate()}")
