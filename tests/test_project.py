import os
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from analysis import headline, load, project  # noqa: E402
from generate_dataset import generate  # noqa: E402
from helpers import load as load_db, queries, run  # noqa: E402

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (Path(__file__).parent.parent / ".env").exists(),
                              reason="needs DATABASE_URL (Neon)")


def test_data_reproduces():
    assert generate().read_text() == generate().read_text()


def test_queries_are_named():
    assert queries(), "sql/queries.sql has no '-- name:' queries"


def test_recovery_keeps_every_security_step():
    # Guardrail: the recovery card may skip only steps the customer already passed, never a verification.
    generate()
    _, flow = load()
    assert (flow[flow.kind != "restart"].in_recovery == 1).all()
    assert (flow[flow.kind == "restart"].in_recovery == 0).all()


def _flow():
    return pd.DataFrame({"trigger": ["new_sim"] * 4 + ["system_error"] * 3,
                         "step_order": [1, 2, 3, 4, 1, 2, 3],
                         "step": ["error_shown", "started_registration_again", "otp_verified", "logged_in",
                                  "error_shown", "retried", "logged_in"],
                         "kind": ["start", "restart", "security", "done", "start", "retry", "done"],
                         "in_recovery": [1, 0, 1, 1, 1, 1, 1]})


def test_scenario_everyone_completes():
    s = pd.DataFrame({"trigger": ["new_sim"] * 20, "last_step_order": [4] * 20})
    p = project(s, _flow()).iloc[0]
    assert p.today_pct == p.projected_pct == 100.0


def test_scenario_half_quit_at_restart():
    s = pd.DataFrame({"trigger": ["new_sim"] * 100, "last_step_order": [1] * 50 + [4] * 50})
    p = project(s, _flow()).iloc[0]
    assert (p.today_pct, p.projected_pct) == (50.0, 100.0)


def test_scenario_system_error_has_no_mechanical_lift():
    s = pd.DataFrame({"trigger": ["system_error"] * 10, "last_step_order": [1, 2, 2, 3, 3, 3, 1, 2, 3, 3]})
    p = project(s, _flow()).iloc[0]
    assert p.today_pct == p.projected_pct == 50.0


def test_headline_is_sane():
    generate()
    h = headline(*load())
    assert 0 < h["today_pct"] < h["projected_pct"] < 100


@needs_db
def test_every_query_runs_on_neon():
    generate()
    load_db()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


@needs_db
def test_sql_projection_matches_pandas():
    generate()
    load_db()
    sql = run("recovery_projection").set_index("trigger")
    py = project(*load()).set_index("trigger")
    for t in py.index:
        assert float(sql.loc[t, "today_pct"]) == pytest.approx(py.loc[t, "today_pct"], abs=0.05)
        assert float(sql.loc[t, "projected_pct"]) == pytest.approx(py.loc[t, "projected_pct"], abs=0.05)
