"""Git deployment agent for pushing generated tests to GitHub."""
import subprocess
import os
from pathlib import Path
from typing import Dict, Any, Optional
import shutil


class DeploymentAgent:
    """Handle Git operations and CI/CD integration."""
    
    def __init__(self, repository_path: str):
        self.repository_path = Path(repository_path)
        self.git_configured = self._check_git_installed()
    
    def _check_git_installed(self) -> bool:
        """Verify Git is installed."""
        try:
            subprocess.run(
                ["git", "--version"],
                capture_output=True,
                check=True,
                cwd=self.repository_path
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    def _run_git_command(self, command: list) -> Dict[str, Any]:
        """Execute Git command."""
        try:
            result = subprocess.run(
                command,
                cwd=self.repository_path,
                capture_output=True,
                text=True,
                check=True
            )
            return {
                "success": True,
                "output": result.stdout.strip(),
                "error": ""
            }
        except subprocess.CalledProcessError as e:
            return {
                "success": False,
                "output": e.stdout,
                "error": e.stderr
            }
    
    def get_current_branch(self) -> str:
        """Get current Git branch name."""
        result = self._run_git_command(["git", "branch", "--show-current"])
        return result.get("output", "main")
    
    def get_remote_url(self) -> Optional[str]:
        """Get remote repository URL."""
        result = self._run_git_command(["git", "remote", "get-url", "origin"])
        return result.get("output") if result["success"] else None
    
    def create_branch(self, branch_name: str) -> Dict[str, Any]:
        """Create and checkout new branch."""
        result = self._run_git_command(["git", "checkout", "-b", branch_name])
        if result["success"]:
            return {"success": True, "branch": branch_name, "message": f"Branch '{branch_name}' created"}
        return {"success": False, "error": result["error"]}
    
    def checkout_branch(self, branch_name: str) -> Dict[str, Any]:
        """Checkout existing branch."""
        result = self._run_git_command(["git", "checkout", branch_name])
        if result["success"]:
            return {"success": True, "branch": branch_name}
        return {"success": False, "error": result["error"]}
    
    def copy_tests_to_repo(self, test_files: Dict[str, str], target_dir: str = "src/test/java") -> Dict[str, Any]:
        """Copy generated test files to repository test directory."""
        try:
            test_path = self.repository_path / target_dir
            test_path.mkdir(parents=True, exist_ok=True)
            
            copied_files = []
            for filename, content in test_files.items():
                file_path = test_path / filename
                file_path.write_text(content, encoding="utf-8")
                copied_files.append(str(file_path.relative_to(self.repository_path)))
            
            return {
                "success": True,
                "files": copied_files,
                "target_dir": str(test_path)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def stage_files(self, files: list = None) -> Dict[str, Any]:
        """Stage files for commit."""
        if files:
            result = self._run_git_command(["git", "add"] + files)
        else:
            result = self._run_git_command(["git", "add", "."])
        
        return result
    
    def commit_changes(self, message: str) -> Dict[str, Any]:
        """Commit staged changes."""
        result = self._run_git_command(["git", "commit", "-m", message])
        return result
    
    def push_to_remote(self, branch: str, force: bool = False) -> Dict[str, Any]:
        """Push commits to remote repository."""
        command = ["git", "push", "origin", branch]
        if force:
            command.append("--force")
        
        result = self._run_git_command(command)
        return result
    
    def create_pull_request_info(self, branch: str) -> Dict[str, str]:
        """Generate pull request information."""
        remote_url = self.get_remote_url()
        if not remote_url:
            return {}
        
        if "github.com" in remote_url:
            repo_path = remote_url.replace("https://github.com/", "").replace(".git", "")
            pr_url = f"https://github.com/{repo_path}/compare/{branch}?expand=1"
            return {
                "platform": "GitHub",
                "pr_url": pr_url,
                "instructions": f"Visit: {pr_url}"
            }
        
        return {"platform": "Unknown", "instructions": "Manual PR creation required"}
    
    def configure_github_actions(self, workflow_type: str = "maven") -> Dict[str, Any]:
        """Create GitHub Actions workflow file."""
        workflows_dir = self.repository_path / ".github" / "workflows"
        workflows_dir.mkdir(parents=True, exist_ok=True)
        
        workflow_content = self._get_workflow_template(workflow_type)
        workflow_file = workflows_dir / "ai-generated-tests.yml"
        
        try:
            workflow_file.write_text(workflow_content, encoding="utf-8")
            return {
                "success": True,
                "file": str(workflow_file.relative_to(self.repository_path)),
                "type": workflow_type
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _get_workflow_template(self, workflow_type: str) -> str:
        """Get CI/CD workflow template."""
        if workflow_type == "maven":
            return """name: AI Generated Tests

on:
  push:
    branches: [ main, develop, ai-tests-* ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up JDK 17
      uses: actions/setup-java@v3
      with:
        java-version: '17'
        distribution: 'temurin'
        cache: maven
    
    - name: Run AI Generated Tests
      run: mvn test
    
    - name: Publish Test Report
      uses: dorny/test-reporter@v1
      if: always()
      with:
        name: Test Results
        path: target/surefire-reports/*.xml
        reporter: java-junit
"""
        elif workflow_type == "gradle":
            return """name: AI Generated Tests

on:
  push:
    branches: [ main, develop, ai-tests-* ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up JDK 17
      uses: actions/setup-java@v3
      with:
        java-version: '17'
        distribution: 'temurin'
        cache: gradle
    
    - name: Run AI Generated Tests
      run: ./gradlew test
    
    - name: Publish Test Report
      uses: dorny/test-reporter@v1
      if: always()
      with:
        name: Test Results
        path: build/test-results/**/*.xml
        reporter: java-junit
"""
        return ""
    
    def interactive_deploy(self, generated_tests: Dict[str, str]) -> Dict[str, Any]:
        """Interactive deployment workflow."""
        print("\n" + "="*70)
        print("🚀 DEPLOYMENT AGENT")
        print("="*70)
        
        if not self.git_configured:
            print("\n❌ Git is not installed or configured")
            return {"success": False, "error": "Git not available"}
        
        print(f"\n📁 Repository: {self.repository_path}")
        print(f"🌿 Current branch: {self.get_current_branch()}")
        print(f"🔗 Remote: {self.get_remote_url()}")
        
        print("\n" + "-"*70)
        print("STEP 1: Choose deployment option")
        print("-"*70)
        print("\n1. Push to current branch")
        print("2. Create new branch and push")
        print("3. Skip deployment")
        
        choice = input("\nEnter choice (1/2/3) [default: 2]: ").strip() or "2"
        
        if choice == "3":
            print("\n⏭️  Deployment skipped")
            return {"success": True, "skipped": True}
        
        target_branch = self.get_current_branch()
        
        if choice == "2":
            default_branch = f"ai-tests-{self._get_timestamp()}"
            branch_name = input(f"\nEnter branch name [{default_branch}]: ").strip() or default_branch
            
            result = self.create_branch(branch_name)
            if not result["success"]:
                print(f"\n❌ Failed to create branch: {result['error']}")
                return result
            
            target_branch = branch_name
            print(f"\n✅ Created branch: {branch_name}")
        
        print("\n" + "-"*70)
        print("STEP 2: Copy test files to repository")
        print("-"*70)
        
        target_dir = input("\nTest directory [src/test/java]: ").strip() or "src/test/java"
        
        test_files = {f"Test{name}.java": code for name, code in generated_tests.items()}
        copy_result = self.copy_tests_to_repo(test_files, target_dir)
        
        if not copy_result["success"]:
            print(f"\n❌ Failed to copy tests: {copy_result['error']}")
            return copy_result
        
        print(f"\n✅ Copied {len(copy_result['files'])} test files:")
        for file in copy_result['files']:
            print(f"   ✓ {file}")
        
        print("\n" + "-"*70)
        print("STEP 3: Git commit")
        print("-"*70)
        
        stage_result = self.stage_files()
        if not stage_result["success"]:
            print(f"\n❌ Failed to stage files: {stage_result['error']}")
            return stage_result
        
        default_msg = f"Add AI-generated tests for {len(test_files)} classes"
        commit_msg = input(f"\nCommit message [{default_msg}]: ").strip() or default_msg
        
        commit_result = self.commit_changes(commit_msg)
        if not commit_result["success"]:
            print(f"\n❌ Failed to commit: {commit_result['error']}")
            return commit_result
        
        print(f"\n✅ Changes committed: {commit_msg}")
        
        print("\n" + "-"*70)
        print("STEP 4: Push to GitHub")
        print("-"*70)
        
        push_confirm = input(f"\nPush to remote branch '{target_branch}'? (y/n) [y]: ").strip().lower() or "y"
        
        if push_confirm != "y":
            print("\n⏭️  Push skipped")
            return {"success": True, "pushed": False, "branch": target_branch}
        
        push_result = self.push_to_remote(target_branch)
        
        if not push_result["success"]:
            print(f"\n❌ Failed to push: {push_result['error']}")
            return push_result
        
        print(f"\n✅ Pushed to remote: {target_branch}")
        
        print("\n" + "-"*70)
        print("STEP 5: CI/CD Configuration")
        print("-"*70)
        print("\n1. Create GitHub Actions workflow")
        print("2. Skip CI/CD setup")
        
        cicd_choice = input("\nEnter choice (1/2) [default: 1]: ").strip() or "1"
        
        if cicd_choice == "1":
            workflow_result = self.configure_github_actions("maven")
            
            if workflow_result["success"]:
                print(f"\n✅ Created workflow: {workflow_result['file']}")
                
                stage_result = self.stage_files([workflow_result['file']])
                commit_result = self.commit_changes("Add GitHub Actions workflow for AI tests")
                push_result = self.push_to_remote(target_branch)
                
                if push_result["success"]:
                    print("✅ Workflow pushed to remote")
        
        if choice == "2":
            pr_info = self.create_pull_request_info(target_branch)
            print("\n" + "-"*70)
            print("📋 PULL REQUEST")
            print("-"*70)
            print(f"\n🔗 {pr_info.get('instructions', 'Create PR manually')}")
        
        return {
            "success": True,
            "branch": target_branch,
            "files_pushed": len(test_files),
            "cicd_configured": cicd_choice == "1"
        }
    
    def _get_timestamp(self) -> str:
        """Get timestamp for branch naming."""
        from datetime import datetime
        return datetime.now().strftime("%Y%m%d-%H%M%S")
