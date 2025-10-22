"""Analysis agent stub.

In the real system this would parse repositories, user stories, and API specs.
"""
from typing import Any, Dict


class AnalysisAgent:
    def analyze(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        # Very small deterministic stub to make tests reproducible.
        return {
            "source": input_data.get("repo", "unknown"),
            "spec": input_data.get("spec", "none"),
            "components": ["ui", "junit", "integration"],
        }
