"""A simple orchestrator that coordinates analysis and test-generation agents.

"""
from typing import Any, Dict

from src.agents.analysis import AnalysisAgent
from src.agents.test_generator import TestGeneratorAgent
from src.ingestors.repository_ingestor import RepositoryIngestor
from src.ingestors.user_stories_ingestor import UserStoriesIngestor
from src.ingestors.api_spec_ingestor import APISpecIngestor


class Orchestrator:
    def __init__(self):
        self.analysis = AnalysisAgent()
        self.tgen = TestGeneratorAgent()

    def run(self, sample_input: Dict[str, Any]) -> Dict[str, Any]:
        """Run a tiny pipeline: ingest sources -> analyze -> generate tests -> validate (stub)."""
        # Step 1: Ingest sources
        ingested_data = self._ingest_sources(sample_input)
        
        # Step 2: Analyze
        analysis = self.analysis.analyze(ingested_data)
        
        # Step 3: Generate tests
        tests = self.tgen.generate_tests(analysis)

        # A real pipeline would call validators, CI/CD integrators, etc.
        return {
            "ingested": ingested_data,
            "analysis": analysis,
            "tests": tests
        }
    
    def _ingest_sources(self, sample_input: Dict[str, Any]) -> Dict[str, Any]:
        """Ingest data from repository, user stories, and API specs."""
        result = {}
        
        # Repository ingestion
        if "repo" in sample_input:
            repo_ingestor = RepositoryIngestor(sample_input["repo"])
            result["repository"] = repo_ingestor.ingest()
        
        # User stories ingestion
        if "user_stories" in sample_input:
            stories_ingestor = UserStoriesIngestor(
                sample_input["user_stories"],
                sample_input.get("stories_type", "markdown")
            )
            result["user_stories"] = stories_ingestor.ingest()
        
        # API specification ingestion
        if "spec" in sample_input:
            api_ingestor = APISpecIngestor(
                sample_input["spec"],
                sample_input.get("spec_format", "openapi")
            )
            result["api_spec"] = api_ingestor.ingest()
            result["test_scenarios"] = api_ingestor.extract_test_scenarios()
        
        return result
