"""Multi-agent testing system with LangGraph orchestration."""
from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph import StateGraph, END
import google.generativeai as genai
import operator
from pathlib import Path
import sys
import os

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.ingestors.repository_ingestor import RepositoryIngestor
from src.agents.deployment_agent import DeploymentAgent


class AgentState(TypedDict):
    """State shared across all agents in the workflow."""
    repository_url: str
    repository_path: str
    test_type: str
    repo_info: Dict[str, Any]
    all_classes: Dict[str, List[Dict]]
    code_analysis: str
    test_plan: str
    generated_tests: Dict[str, str]
    validation_results: Dict[str, Any]
    deployment_result: Dict[str, Any]
    messages: Annotated[List[str], operator.add]
    current_step: str
    error: str


class MultiAgentTestingSystem:
    """Multi-agent system for automated test generation."""
    
    def __init__(self, api_key: str):
        """Initialize the system with Gemini API credentials."""
        self.api_key = api_key
        genai.configure(api_key=api_key)
        
        self.analysis_model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={'temperature': 0.3, 'max_output_tokens': 8192}
        )
        
        self.unit_test_model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={'temperature': 0.7, 'max_output_tokens': 8192}
        )
        
        self.integration_test_model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={'temperature': 0.6, 'max_output_tokens': 8192}
        )
        
        self.ui_test_model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={'temperature': 0.5, 'max_output_tokens': 8192}
        )
        
        self.validation_model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={'temperature': 0.2, 'max_output_tokens': 4096}
        )
        
        self.ingestor = None
        self.workflow = self._build_workflow()
    
    def _build_workflow(self) -> StateGraph:
        """Construct the LangGraph workflow."""
        workflow = StateGraph(AgentState)
        
        workflow.add_node("ingest_repository", self.ingest_repository_node)
        workflow.add_node("code_analysis_agent", self.code_analysis_agent_node)
        workflow.add_node("junit_unit_test_agent", self.junit_unit_test_agent_node)
        workflow.add_node("integration_test_agent", self.integration_test_agent_node)
        workflow.add_node("ui_test_agent", self.ui_test_agent_node)
        workflow.add_node("validation_agent", self.validation_agent_node)
        workflow.add_node("deployment_agent", self.deployment_agent_node)
        workflow.add_node("report_generator", self.report_generator_node)
        
        workflow.set_entry_point("ingest_repository")
        workflow.add_edge("ingest_repository", "code_analysis_agent")
        
        workflow.add_conditional_edges(
            "code_analysis_agent",
            self.route_to_test_agent,
            {
                "unit": "junit_unit_test_agent",
                "integration": "integration_test_agent",
                "ui": "ui_test_agent"
            }
        )
        
        workflow.add_edge("junit_unit_test_agent", "validation_agent")
        workflow.add_edge("integration_test_agent", "validation_agent")
        workflow.add_edge("ui_test_agent", "validation_agent")
        workflow.add_edge("validation_agent", "deployment_agent")
        workflow.add_edge("deployment_agent", "report_generator")
        workflow.add_edge("report_generator", END)
        
        return workflow.compile()
    
    def route_to_test_agent(self, state: AgentState) -> str:
        """Route to appropriate test agent based on user selection."""
        test_type = state.get("test_type", "unit")
        print(f"\n🔀 Routing to {test_type.upper()} test generation agent...")
        return test_type
    
    def ingest_repository_node(self, state: AgentState) -> AgentState:
        """Clone repository and extract code structure."""
        print("\n" + "="*70)
        print("📥 STEP 1: REPOSITORY INGESTION")
        print("="*70)
        
        repo_url = state["repository_url"]
        print(f"\n🔄 Cloning repository: {repo_url}")
        
        try:
            self.ingestor = RepositoryIngestor(repo_url)
            result = self.ingestor.ingest()
            
            if not result["success"]:
                state["error"] = result.get("error", "Unknown error")
                state["messages"].append(f"❌ Repository ingestion failed: {state['error']}")
                return state
            
            all_classes = self.ingestor.get_all_classes()
            
            state["repository_path"] = result["local_path"]
            state["repo_info"] = {
                "local_path": result["local_path"],
                "total_files": result["total_files"],
                "languages": result["languages"],
                "structure": result["structure"]
            }
            state["all_classes"] = all_classes
            state["current_step"] = "ingest_repository"
            
            total_classes = sum(len(classes) for classes in all_classes.values())
            state["messages"].append(
                f"✅ Repository ingested: {total_classes} classes found in {len(all_classes)} files"
            )
            
            print(f"✅ Repository loaded: {result['local_path']}")
            print(f"📊 Total files: {result['total_files']}")
            print(f"💻 Languages: {', '.join(result['languages'])}")
            print(f"🏗️  Classes found: {total_classes}")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in repository ingestion: {e}")
        
        return state
    
    def code_analysis_agent_node(self, state: AgentState) -> AgentState:
        """Analyze code architecture and generate test recommendations."""
        print("\n" + "="*70)
        print("🤖 STEP 2: CODE ANALYSIS AGENT (Gemini 2.0 Flash)")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            all_classes = state["all_classes"]
            class_summary = []
            
            for file_path, classes in list(all_classes.items())[:10]:
                class_summary.append(f"\n📄 {file_path}")
                for cls in classes:
                    class_summary.append(f"  └─ {cls['name']} ({cls['language']})")
                    if cls.get('methods'):
                        methods_str = ', '.join(cls['methods'][:8])
                        if len(cls['methods']) > 8:
                            methods_str += f" ... (+{len(cls['methods'])-8} more)"
                        class_summary.append(f"     Methods: {methods_str}")
            
            detailed_analysis = []
            for file_path, classes in list(all_classes.items())[:3]:
                for cls in classes[:2]:
                    class_info = self.ingestor.get_class_methods(cls['name'])
                    if class_info.get('found'):
                        code_info = self.ingestor.get_class_code(cls['name'])
                        detailed_analysis.append({
                            'name': cls['name'],
                            'file': file_path,
                            'methods': class_info.get('methods', []),
                            'code': code_info.get('code', '')[:800] if code_info.get('found') else ''
                        })
            analysis_prompt = f"""You are an expert code analyzer. Analyze this repository for test generation.

REPOSITORY INFO:
- Path: {state['repo_info']['local_path']}
- Files: {state['repo_info']['total_files']}
- Languages: {', '.join(state['repo_info']['languages'])}
- Classes: {sum(len(c) for c in all_classes.values())}

CLASSES OVERVIEW:
{chr(10).join(class_summary)}

DETAILED CLASS ANALYSIS:
{chr(10).join([f"{'─'*60}\n{cls['name']} in {cls['file']}\nMethods: {len(cls['methods'])}\nCode Preview:\n{cls['code'][:500]}\n" for cls in detailed_analysis])}

Generate a comprehensive analysis report including:
1. Architecture Overview
2. Key Classes and Their Responsibilities
3. Critical Methods That Need Testing
4. Test Coverage Recommendations
5. Risk Areas and Edge Cases to Consider

Be specific and actionable for test generation."""
            
            print("\n🔍 Analyzing codebase...")
            response = self.analysis_model.generate_content(analysis_prompt)
            analysis_report = response.text
            
            state["code_analysis"] = analysis_report
            state["current_step"] = "code_analysis"
            state["messages"].append("✅ Code analysis completed")
            
            print("\n✅ Analysis complete!")
            print(f"\n📋 Analysis Summary (first 500 chars):")
            print("-" * 70)
            print(analysis_report[:500] + "...")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in code analysis: {e}")
            print(f"\n❌ Analysis failed: {e}")
        
        return state
    
    def junit_unit_test_agent_node(self, state: AgentState) -> AgentState:
        """Generate JUnit unit tests with Mockito."""
        print("\n" + "="*70)
        print("🧪 STEP 3: JUNIT UNIT TEST AGENT (Specialized)")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            generated_tests = self._generate_tests(
                state,
                agent_type="JUnit Unit Test",
                model=self.unit_test_model,
                test_prompt_template="""You are a JUnit 5 and Mockito expert. Generate comprehensive UNIT TESTS.

CODE ANALYSIS CONTEXT:
{analysis}

CLASS TO TEST:
Name: {class_name}
File: {file_path}
Language: {language}

METHODS:
{methods}

SOURCE CODE:
{code}

Generate JUnit 5 unit tests with:
1. @BeforeEach setup with Mockito mocks
2. Test each public method in ISOLATION
3. Use @Mock and @InjectMocks for dependencies
4. Test edge cases: null, empty, boundary values
5. Use meaningful assertions (assertEquals, assertTrue, assertThrows)
6. Include negative test cases

IMPORTANT:
- Focus on UNIT testing (isolate the class)
- Mock ALL external dependencies
- Use Mockito.when() for stubbing
- Test behavior, not implementation
- Include javadoc for complex tests

Return ONLY the complete Java test class code."""
            )
            
            state["generated_tests"] = generated_tests
            state["current_step"] = "junit_unit_test"
            state["messages"].append(f"✅ Generated {len(generated_tests)} JUnit unit test suites")
            
            print(f"\n✅ JUnit unit test generation complete! {len(generated_tests)} test suites created")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in JUnit test generation: {e}")
            print(f"\n❌ JUnit test generation failed: {e}")
        
        return state
    
    def integration_test_agent_node(self, state: AgentState) -> AgentState:
        """Generate integration tests for component interactions."""
        print("\n" + "="*70)
        print("🔗 STEP 3: INTEGRATION TEST AGENT (Specialized)")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            generated_tests = self._generate_tests(
                state,
                agent_type="Integration Test",
                model=self.integration_test_model,
                test_prompt_template="""You are an integration testing expert. Generate INTEGRATION TESTS.

CODE ANALYSIS CONTEXT:
{analysis}

CLASS TO TEST:
Name: {class_name}
File: {file_path}
Language: {language}

METHODS:
{methods}

SOURCE CODE:
{code}

Generate integration tests with:
1. @SpringBootTest or @DataJpaTest (if Spring application)
2. Test interactions between multiple components
3. Use real or embedded databases (H2, TestContainers)
4. Test REST API endpoints if applicable
5. Verify data persistence and retrieval
6. Test transaction boundaries
7. Include @Transactional for rollback

IMPORTANT:
- Test REAL interactions between components
- Use minimal mocking (only for external systems)
- Test database queries and transactions
- Verify end-to-end flows
- Include setup/teardown for test data
- Use @TestConfiguration if needed

Return ONLY the complete Java integration test class code."""
            )
            
            state["generated_tests"] = generated_tests
            state["current_step"] = "integration_test"
            state["messages"].append(f"✅ Generated {len(generated_tests)} integration test suites")
            
            print(f"\n✅ Integration test generation complete! {len(generated_tests)} test suites created")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in integration test generation: {e}")
            print(f"\n❌ Integration test generation failed: {e}")
        
        return state
    
    def ui_test_agent_node(self, state: AgentState) -> AgentState:
        """Generate UI/E2E tests with Selenium WebDriver."""
        print("\n" + "="*70)
        print("🖥️  STEP 3: UI/E2E TEST AGENT (Specialized)")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            generated_tests = self._generate_tests(
                state,
                agent_type="UI/E2E Test",
                model=self.ui_test_model,
                test_prompt_template="""You are a UI/E2E testing expert. Generate END-TO-END UI TESTS.

CODE ANALYSIS CONTEXT:
{analysis}

CLASS TO TEST:
Name: {class_name}
File: {file_path}
Language: {language}

METHODS:
{methods}

SOURCE CODE:
{code}

Generate Selenium WebDriver UI tests with:
1. @BeforeEach setup WebDriver (ChromeDriver)
2. @AfterEach quit driver
3. Test user workflows end-to-end
4. Use Page Object Model pattern
5. Test form submissions, button clicks, navigation
6. Verify UI elements (WebElement locators)
7. Include explicit waits (WebDriverWait)
8. Test responsive behavior if applicable

IMPORTANT:
- Test from USER perspective
- Test complete user journeys
- Use meaningful CSS/XPath selectors
- Add proper waits (avoid Thread.sleep)
- Test error messages and validation
- Include screenshots on failure
- Use @DisplayName for readable test names

Return ONLY the complete Java Selenium test class code."""
            )
            
            state["generated_tests"] = generated_tests
            state["current_step"] = "ui_test"
            state["messages"].append(f"✅ Generated {len(generated_tests)} UI/E2E test suites")
            
            print(f"\n✅ UI/E2E test generation complete! {len(generated_tests)} test suites created")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in UI test generation: {e}")
            print(f"\n❌ UI test generation failed: {e}")
        
        return state
    
    def _generate_tests(self, state: AgentState, agent_type: str, model, test_prompt_template: str) -> Dict[str, str]:
        """Core test generation logic shared across agents."""
        all_classes = state["all_classes"]
        code_analysis = state["code_analysis"]
        
        generated_tests = {}
        classes_to_test = []
        
        for file_path, classes in list(all_classes.items())[:3]:
            for cls in classes[:2]:
                classes_to_test.append((file_path, cls['name']))
        
        print(f"\n🎯 Generating {agent_type} tests for {len(classes_to_test)} classes...")
        
        for file_path, class_name in classes_to_test:
            print(f"   └─ Generating {agent_type} tests for {class_name}...")
            
            class_info = self.ingestor.get_class_methods(class_name)
            code_info = self.ingestor.get_class_code(class_name)
            
            if not class_info.get('found'):
                continue
            
            language = class_info.get('language', 'Python')
            methods_str = '\n'.join([
                f"- {m.get('name')}({', '.join(m.get('args', []))})"
                for m in class_info['methods'][:10]
            ])
            
            test_prompt = test_prompt_template.format(
                analysis=code_analysis[:1000],
                class_name=class_name,
                file_path=file_path,
                language=language,
                methods=methods_str,
                code=code_info.get('code', '')[:1500] if code_info.get('found') else 'Code not available'
            )
            
            response = model.generate_content(test_prompt)
            test_code = response.text
            
            if '```' in test_code:
                lines = test_code.split('\n')
                code_lines = []
                in_code = False
                for line in lines:
                    if line.startswith('```'):
                        in_code = not in_code
                        continue
                    if in_code:
                        code_lines.append(line)
                test_code = '\n'.join(code_lines)
            
            generated_tests[class_name] = test_code
        
        return generated_tests
    
    def validation_agent_node(self, state: AgentState) -> AgentState:
        """Validate generated tests for quality and completeness."""
        print("\n" + "="*70)
        print("✅ STEP 4: VALIDATION AGENT (Gemini 2.0 Flash)")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            generated_tests = state["generated_tests"]
            validation_results = {}
            
            print(f"\n🔍 Validating {len(generated_tests)} test suites...")
            
            for class_name, test_code in generated_tests.items():
                print(f"   └─ Validating tests for {class_name}...")
                
                validation_prompt = f"""You are a test quality validator. Review this test code.

TEST CODE FOR: {class_name}
```
{test_code[:1000]}
```

Evaluate:
1. Test Coverage - Does it test all important methods?
2. Edge Cases - Are edge cases covered?
3. Assertions - Are assertions meaningful?
4. Code Quality - Is the test code well-structured?
5. Completeness - Is anything missing?

Provide:
- Score (1-10)
- Strengths (bullet points)
- Improvements needed (bullet points)
- Overall assessment

Be concise."""
                
                response = self.validation_model.generate_content(validation_prompt)
                validation_results[class_name] = response.text
            
            state["validation_results"] = validation_results
            state["current_step"] = "validation"
            state["messages"].append("✅ Test validation completed")
            
            print(f"\n✅ Validation complete!")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in validation: {e}")
            print(f"\n❌ Validation failed: {e}")
        
        return state
    
    def deployment_agent_node(self, state: AgentState) -> AgentState:
        """Deploy generated tests to GitHub repository."""
        print("\n" + "="*70)
        print("🚀 STEP 5: DEPLOYMENT AGENT")
        print("="*70)
        
        if state.get("error"):
            print(f"⚠️  Skipping due to previous error: {state['error']}")
            return state
        
        try:
            deployment_agent = DeploymentAgent(state["repository_path"])
            
            deploy_choice = input("\n❓ Deploy tests to GitHub? (y/n) [y]: ").strip().lower() or "y"
            
            if deploy_choice != "y":
                print("\n⏭️  Deployment skipped by user")
                state["deployment_result"] = {"success": True, "skipped": True}
                state["messages"].append("⏭️  Deployment skipped")
                return state
            
            deployment_result = deployment_agent.interactive_deploy(state["generated_tests"])
            
            state["deployment_result"] = deployment_result
            state["current_step"] = "deployment"
            
            if deployment_result.get("success"):
                state["messages"].append(
                    f"✅ Deployment completed - Branch: {deployment_result.get('branch', 'N/A')}"
                )
            else:
                state["messages"].append(f"⚠️  Deployment failed: {deployment_result.get('error', 'Unknown')}")
            
        except Exception as e:
            state["error"] = str(e)
            state["messages"].append(f"❌ Error in deployment: {e}")
            print(f"\n❌ Deployment failed: {e}")
        
        return state
    
    def report_generator_node(self, state: AgentState) -> AgentState:
        """Generate final execution report."""
        print("\n" + "="*70)
        print("📄 STEP 6: REPORT GENERATION")
        print("="*70)
        
        state["current_step"] = "completed"
        state["messages"].append("✅ Pipeline completed successfully")
        
        print("\n✅ All agents completed successfully!")
        print(f"📊 Total messages: {len(state['messages'])}")
        
        return state
    
    def run(self, repository_url: str, test_type: str = "unit") -> Dict[str, Any]:
        """Execute the multi-agent pipeline with specified test type."""
        print("\n" + "╔" + "="*68 + "╗")
        print("║" + " "*15 + "MULTI-AGENT AI TESTING SYSTEM" + " "*24 + "║")
        print("║" + " "*20 + "Powered by LangGraph + Gemini" + " "*19 + "║")
        print("╚" + "="*68 + "╝")
        
        valid_types = ["unit", "integration", "ui"]
        if test_type not in valid_types:
            raise ValueError(f"Invalid test_type '{test_type}'. Must be one of: {valid_types}")
        
        print(f"\n🎯 Test Type Selected: {test_type.upper()}")
        print("="*70)
        
        initial_state = AgentState(
            repository_url=repository_url,
            repository_path="",
            test_type=test_type,
            repo_info={},
            all_classes={},
            code_analysis="",
            test_plan="",
            generated_tests={},
            validation_results={},
            deployment_result={},
            messages=[],
            current_step="init",
            error=""
        )
        
        final_state = self.workflow.invoke(initial_state)
        return final_state


def main():
    """Run interactive test generation."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    API_KEY = os.getenv("GEMINI_API_KEY")
    if not API_KEY:
        raise ValueError("GEMINI_API_KEY not found in environment variables")
    
    REPO_URL = "https://github.com/AzizMoussi/AiTesterInput"
    
    print("\n" + "="*70)
    print("🎯 CHOOSE TEST TYPE")
    print("="*70)
    print("\n1. Unit Tests (JUnit + Mockito)")
    print("   - Test classes in isolation")
    print("   - Mock external dependencies")
    print("   - Fast execution\n")
    
    print("2. Integration Tests (Spring Boot Test)")
    print("   - Test component interactions")
    print("   - Real database connections")
    print("   - Service layer testing\n")
    
    print("3. UI/E2E Tests (Selenium WebDriver)")
    print("   - Test user workflows")
    print("   - Browser automation")
    print("   - End-to-end scenarios\n")
    
    choice = input("Enter your choice (1/2/3) [default: 1]: ").strip() or "1"
    
    test_type_map = {
        "1": "unit",
        "2": "integration",
        "3": "ui"
    }
    
    test_type = test_type_map.get(choice, "unit")
    
    print(f"\n✅ Selected: {test_type.upper()} tests")
    print("="*70)
    
    system = MultiAgentTestingSystem(api_key=API_KEY)
    result = system.run(REPO_URL, test_type=test_type)
    print("\n" + "="*70)
    print("📋 FINAL RESULTS")
    print("="*70)
    
    print(f"\n📁 Repository: {result['repository_path']}")
    print(f"🏗️  Classes analyzed: {len(result['all_classes'])}")
    print(f"🧪 Tests generated: {len(result['generated_tests'])}")
    
    if result.get("deployment_result"):
        deploy = result["deployment_result"]
        if deploy.get("skipped"):
            print("⏭️  Deployment: Skipped")
        elif deploy.get("success"):
            print(f"✅ Deployment: SUCCESS")
            print(f"   🌿 Branch: {deploy.get('branch')}")
            print(f"   📦 Files pushed: {deploy.get('files_pushed')}")
            print(f"   ⚙️  CI/CD configured: {deploy.get('cicd_configured')}")
    
    if result.get("error"):
        print(f"\n❌ Pipeline error: {result['error']}")
    else:
        print(f"\n✅ Pipeline Status: SUCCESS")
    
    print(f"\n📝 Pipeline Log:")
    for msg in result['messages']:
        print(f"  {msg}")
    
    output_dir = Path("test_output")
    output_dir.mkdir(exist_ok=True)
    
    if result.get('code_analysis'):
        with open(output_dir / "code_analysis_report.md", "w", encoding="utf-8") as f:
            f.write(f"# Code Analysis Report\n\n")
            f.write(f"**Repository**: {result['repository_url']}\n\n")
            f.write(result['code_analysis'])
        print(f"\n💾 Analysis report saved: {output_dir / 'code_analysis_report.md'}")
    
    if result.get('generated_tests'):
        tests_dir = output_dir / "generated_tests"
        tests_dir.mkdir(exist_ok=True)
        
        for class_name, test_code in result['generated_tests'].items():
            test_file = tests_dir / f"Test{class_name}.java"
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_code)
        
        print(f"💾 Generated tests saved: {tests_dir}")
    
    if result.get('validation_results'):
        with open(output_dir / "validation_report.md", "w", encoding="utf-8") as f:
            f.write("# Test Validation Report\n\n")
            for class_name, validation in result['validation_results'].items():
                f.write(f"## {class_name}\n\n")
                f.write(validation)
                f.write("\n\n---\n\n")
        print(f"💾 Validation report saved: {output_dir / 'validation_report.md'}")
    
    print("\n" + "="*70)
    print("✅ MULTI-AGENT PIPELINE COMPLETED!")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
