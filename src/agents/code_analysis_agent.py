"""
Code Analysis Agent using LangChain and Gemini.

This agent analyzes repositories and generates comprehensive reports
for test generation.
"""
from typing import Dict, Any, List
import google.generativeai as genai
import json
import os
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.ingestors.repository_ingestor import RepositoryIngestor


class CodeAnalysisAgent:
    """AI Agent that analyzes code repositories using Gemini."""
    
    def __init__(self, api_key: str):
        """
        Initialize the Code Analysis Agent.
        
        Args:
            api_key: Google AI API key for Gemini
        """
        self.api_key = api_key
        
        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Initialize model with function calling
        self.model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            generation_config={
                'temperature': 0.3,
                'top_p': 0.95,
                'max_output_tokens': 8192,
            }
        )
        
        self.ingestor = None
        self.repo_result = None
        
        # System prompt
        self.system_prompt = """You are an expert code analyzer AI assistant. Your role is to thoroughly analyze code repositories and generate comprehensive reports for test generation purposes.

Your analysis should include:

1. **Architecture Overview**:
   - Overall project structure and organization
   - Main components and their relationships
   - Design patterns used

2. **Class Analysis**:
   - Purpose and responsibility of each class
   - Methods and their functionality
   - Dependencies and inheritance relationships
   - Complexity assessment

3. **Code Quality Assessment**:
   - Code organization and modularity
   - Naming conventions
   - Potential issues or code smells

4. **Test Generation Recommendations**:
   - Classes that need unit tests
   - Critical methods to test
   - Edge cases to consider
   - Integration test scenarios
   - Suggested test coverage priorities

5. **Risk Assessment**:
   - Complex methods that need careful testing
   - Areas with high coupling
   - Potential failure points

Generate a detailed, structured report that will help the Test Generator Agent create comprehensive test suites."""
    
    def _get_all_classes_info(self) -> str:
        """Get all classes information as formatted text."""
        if not self.ingestor:
            return "Error: No repository loaded."
        
        all_classes = self.ingestor.get_all_classes()
        
        if not all_classes:
            return "No classes found in the repository."
        
        result = []
        total = sum(len(classes) for classes in all_classes.values())
        result.append(f"Found {total} classes in {len(all_classes)} files:\n")
        
        for file_path, classes in all_classes.items():
            result.append(f"\nFile: {file_path}")
            for cls in classes:
                result.append(f"  Class: {cls['name']} (line {cls['line']}, {cls['language']})")
                if cls.get('bases'):
                    result.append(f"    Extends: {', '.join(cls['bases'])}")
                if cls.get('methods'):
                    result.append(f"    Methods ({len(cls['methods'])}): {', '.join(cls['methods'][:15])}")
                    if len(cls['methods']) > 15:
                        result.append(f"      ... and {len(cls['methods']) - 15} more methods")
        
        return "\n".join(result)
    
    def _get_class_details(self, class_name: str) -> str:
        """Get detailed information about a specific class."""
        if not self.ingestor:
            return "Error: No repository loaded."
        
        # Get methods
        class_info = self.ingestor.get_class_methods(class_name)
        
        if not class_info.get('found'):
            return f"Class '{class_name}' not found."
        
        result = []
        result.append(f"Class: {class_info['class_name']}")
        result.append(f"File: {class_info['file_path']}")
        result.append(f"Line: {class_info['line']}")
        result.append(f"Language: {class_info['language']}")
        
        if class_info.get('bases'):
            result.append(f"Inherits from: {', '.join(class_info['bases'])}")
        
        if class_info.get('docstring'):
            result.append(f"\nDocstring: {class_info['docstring'][:300]}")
        
        result.append(f"\nMethods ({len(class_info['methods'])}):")
        
        for method in class_info['methods']:
            if class_info['language'] == 'Python':
                args = ', '.join(method.get('args', []))
                result.append(f"  - {method['name']}({args})")
                if method.get('docstring'):
                    result.append(f"    Doc: {method['docstring'][:100]}")
            else:  # Java
                return_type = method.get('return_type', 'void')
                args = ', '.join(method.get('args', []))
                modifiers = ' '.join(method.get('modifiers', []))
                result.append(f"  - {modifiers} {return_type} {method['name']}({args})".strip())
        
        # Get source code
        code_info = self.ingestor.get_class_code(class_name)
        if code_info.get('found'):
            result.append(f"\n\nSource Code (lines {code_info['line_start']}-{code_info['line_end']}):")
            result.append('─' * 60)
            # Limit code to 1000 chars
            code = code_info['code']
            if len(code) > 1000:
                result.append(code[:1000] + "\n... (truncated)")
            else:
                result.append(code)
            result.append('─' * 60)
        
        return "\n".join(result)
    
    def analyze_repository(self, repo_url_or_path: str) -> Dict[str, Any]:
        """
        Analyze a repository and generate a comprehensive report.
        
        Args:
            repo_url_or_path: GitHub URL or local path to repository
        
        Returns:
            Dictionary with analysis report and metadata
        """
        print(f"\n{'='*70}")
        print("🤖 CODE ANALYSIS AGENT - Powered by Gemini 2.0 Flash")
        print(f"{'='*70}\n")
        
        # Step 1: Load repository
        print(f"📥 Loading repository: {repo_url_or_path}")
        self.ingestor = RepositoryIngestor(repo_url_or_path)
        self.repo_result = self.ingestor.ingest()
        
        if not self.repo_result["success"]:
            return {
                "success": False,
                "error": self.repo_result.get("error"),
                "analysis": None
            }
        
        print(f"✅ Repository loaded: {self.repo_result['local_path']}")
        print(f"📊 Files: {self.repo_result['total_files']}")
        print(f"💻 Languages: {', '.join(self.repo_result['languages'])}\n")
        
        # Step 2: Gather all classes information
        print(f"🔍 Extracting classes and methods...\n")
        all_classes_info = self._get_all_classes_info()
        
        # Step 3: Get detailed analysis of key classes
        print(f"📝 Analyzing key classes in detail...\n")
        all_classes = self.ingestor.get_all_classes()
        
        class_details = []
        for file_path, classes in list(all_classes.items())[:5]:  # Analyze first 5 files
            for cls in classes[:2]:  # First 2 classes per file
                print(f"   └─ Analyzing {cls['name']}...")
                details = self._get_class_details(cls['name'])
                class_details.append(details)
        
        # Step 4: Create analysis prompt
        analysis_prompt = f"""{self.system_prompt}

==============================================================================
REPOSITORY INFORMATION
==============================================================================

Location: {self.repo_result['local_path']}
Total Files: {self.repo_result['total_files']}
Languages: {', '.join(self.repo_result['languages'])}
Has Tests: {self.repo_result['structure'].get('has_tests', False)}
Config Files: {self.repo_result['structure'].get('config_files', [])}
Entry Points: {self.repo_result['structure'].get('entry_points', [])}

==============================================================================
ALL CLASSES IN REPOSITORY
==============================================================================

{all_classes_info}

==============================================================================
DETAILED CLASS ANALYSIS
==============================================================================

{chr(10).join(['─'*70 + chr(10) + detail + chr(10) for detail in class_details])}

==============================================================================
YOUR TASK
==============================================================================

Based on the above information, generate a comprehensive code analysis report that includes:

1. **Architecture Overview** - Overall structure and design
2. **Class-by-Class Analysis** - Purpose, methods, and complexity
3. **Code Quality Assessment** - Organization, patterns, issues
4. **Test Generation Recommendations** - What to test and how
5. **Risk Assessment** - Complex areas and potential issues

Format your report in clear Markdown with sections and bullet points.
Make it actionable for the Test Generator Agent."""
        
        # Step 5: Generate analysis with Gemini
        print(f"\n🤖 Generating AI-powered analysis report...\n")
        print(f"{'-'*70}\n")
        
        try:
            response = self.model.generate_content(analysis_prompt)
            analysis_report = response.text
            
            print(f"\n{'-'*70}\n")
            print(f"✅ Analysis complete!\n")
            
            return {
                "success": True,
                "repository": {
                    "url": repo_url_or_path,
                    "local_path": self.repo_result['local_path'],
                    "languages": self.repo_result['languages'],
                    "total_files": self.repo_result['total_files'],
                    "structure": self.repo_result['structure']
                },
                "analysis": analysis_report,
                "classes_analyzed": len(class_details)
            }
            
        except Exception as e:
            print(f"\n❌ Analysis failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "analysis": None
            }


def main():
    """Test the Code Analysis Agent."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    API_KEY = os.getenv("GEMINI_API_KEY")
    if not API_KEY:
        raise ValueError("GEMINI_API_KEY not found in environment variables")

    # Just for testing
    REPO_URL = "https://github.com/AzizMoussi/AiTesterInput"
    
    # Create agent
    agent = CodeAnalysisAgent(api_key=API_KEY)
    
    # Analyze repository
    result = agent.analyze_repository(REPO_URL)
    
    if result["success"]:
        print(f"\n{'='*70}")
        print("📋 ANALYSIS REPORT")
        print(f"{'='*70}\n")
        print(result["analysis"])
        print(f"\n{'='*70}\n")
        
        # Save report to file
        report_file = Path("analysis_report.md")
        with open(report_file, "w", encoding="utf-8") as f:
            f.write(f"# Code Analysis Report\n\n")
            f.write(f"**Repository**: {result['repository']['url']}\n")
            f.write(f"**Languages**: {', '.join(result['repository']['languages'])}\n")
            f.write(f"**Total Files**: {result['repository']['total_files']}\n\n")
            f.write(f"---\n\n")
            f.write(result["analysis"])
        
        print(f"💾 Report saved to: {report_file.absolute()}")
    else:
        print(f"\n❌ Analysis failed: {result.get('error')}")


if __name__ == "__main__":
    main()
