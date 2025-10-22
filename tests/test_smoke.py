from src.agents.orchestrator import Orchestrator


def test_orchestrator_runs():
    orch = Orchestrator()
    res = orch.run({"repo": "r", "spec": "s"})
    assert "analysis" in res and "tests" in res
    assert res["analysis"]["source"] == "r"
