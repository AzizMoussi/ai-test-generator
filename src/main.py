"""
Sample entrypoint for the AiTester scaffold.

This script runs a tiny orchestrator that wires together placeholder agents.
"""
from src.agents.orchestrator import Orchestrator


def main():
    orch = Orchestrator()
    result = orch.run(sample_input={"repo": "example-repo", "spec": "api.yaml"})
    print("Orchestrator finished. Result:", result)


if __name__ == "__main__":
    main()
