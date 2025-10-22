"""Repository code ingestion and analysis."""
from typing import Dict, List, Any, Optional
from pathlib import Path
import subprocess
import os
import shutil
from datetime import datetime


class RepositoryIngestor:
    """Clone and analyze code repositories."""
    STORAGE_PATH = Path(r"D:\DataProject")
    
    def __init__(self, repo_url: str):
        self.repo_url = repo_url
        self.local_path: Optional[Path] = None
        self.is_cloned = False
        self.STORAGE_PATH.mkdir(parents=True, exist_ok=True)
    
    def ingest(self) -> Dict[str, Any]:
        """Clone repository and extract metadata."""
        try:
            if self._is_github_url(self.repo_url):
                clone_result = self._clone_repository()
                if not clone_result["success"]:
                    return clone_result
            else:
                self.local_path = Path(self.repo_url)
                if not self.local_path.exists():
                    return {
                        "success": False,
                        "error": f"Local path does not exist: {self.repo_url}",
                        "local_path": None,
                    }
            
            files = self._list_files()
            structure = self._analyze_structure()
            return {
                "success": True,
                "local_path": str(self.local_path),
                "repo_url": self.repo_url,
                "is_cloned": self.is_cloned,
                "languages": self._detect_languages(files),
                "files": files,
                "structure": structure,
                "total_files": len(files),
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "local_path": str(self.local_path) if self.local_path else None,
            }
    
    def _is_github_url(self, url: str) -> bool:
        """Check if the given string is a GitHub URL."""
        github_patterns = ["github.com", "https://", "git@github"]
        return any(pattern in url for pattern in github_patterns)
    
    def _clone_repository(self) -> Dict[str, Any]:
        """
        Clone the GitHub repository to D:\\DataProject.
        
        Returns:
            Dictionary with success status and local path.
        """
        try:
            # Extract repository name from URL
            repo_name = self._extract_repo_name(self.repo_url)
            
            # Create unique folder name with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            folder_name = f"{repo_name}_{timestamp}"
            self.local_path = self.STORAGE_PATH / folder_name
            
            # Clone the repository
            print(f"Cloning repository: {self.repo_url}")
            print(f"Destination: {self.local_path}")
            
            result = subprocess.run(
                ["git", "clone", self.repo_url, str(self.local_path)],
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes timeout
            )
            
            if result.returncode == 0:
                self.is_cloned = True
                print(f"✓ Successfully cloned to: {self.local_path}")
                return {
                    "success": True,
                    "local_path": str(self.local_path),
                    "message": f"Repository cloned successfully to {self.local_path}",
                }
            else:
                error_msg = result.stderr or result.stdout
                print(f"✗ Clone failed: {error_msg}")
                return {
                    "success": False,
                    "error": f"Git clone failed: {error_msg}",
                    "local_path": None,
                }
                
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "Clone operation timed out (>5 minutes)",
                "local_path": None,
            }
        except FileNotFoundError:
            return {
                "success": False,
                "error": "Git is not installed or not in PATH. Please install Git.",
                "local_path": None,
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error during clone: {str(e)}",
                "local_path": None,
            }
    
    def _extract_repo_name(self, url: str) -> str:
        """Extract repository name from GitHub URL."""
        # Remove .git suffix if present
        url = url.rstrip("/").replace(".git", "")
        
        # Extract the last part of the URL (repo name)
        repo_name = url.split("/")[-1]
        
        # Clean up the name
        repo_name = repo_name.replace(" ", "_")
        
        return repo_name
    
    def _list_files(self) -> List[str]:
        """List source files in the repository."""
        if not self.local_path or not self.local_path.exists():
            return []
        
        files = []
        # Common source code extensions
        source_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".c", ".h",
            ".cs", ".go", ".rb", ".php", ".swift", ".kt", ".rs", ".scala",
            ".r", ".sql", ".html", ".css", ".scss", ".vue", ".yaml", ".yml",
            ".json", ".xml", ".md"
        }
        
        # Walk through the directory
        for root, dirs, filenames in os.walk(self.local_path):
            # Skip common directories to ignore
            dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}]
            
            for filename in filenames:
                if any(filename.endswith(ext) for ext in source_extensions):
                    full_path = Path(root) / filename
                    # Store relative path from repo root
                    relative_path = full_path.relative_to(self.local_path)
                    files.append(str(relative_path))
        
        return sorted(files)
    
    def _detect_languages(self, files: List[str]) -> List[str]:
        """Detect programming languages used in the repository."""
        language_map = {
            ".py": "Python",
            ".js": "JavaScript",
            ".ts": "TypeScript",
            ".jsx": "React/JSX",
            ".tsx": "React/TSX",
            ".java": "Java",
            ".cpp": "C++",
            ".c": "C",
            ".cs": "C#",
            ".go": "Go",
            ".rb": "Ruby",
            ".php": "PHP",
            ".swift": "Swift",
            ".kt": "Kotlin",
            ".rs": "Rust",
            ".scala": "Scala",
        }
        
        languages = set()
        for file in files:
            ext = Path(file).suffix
            if ext in language_map:
                languages.add(language_map[ext])
        
        return sorted(list(languages))
    
    def _analyze_structure(self) -> Dict[str, Any]:
        """Analyze the repository structure (modules, classes, functions)."""
        if not self.local_path or not self.local_path.exists():
            return {}
        
        structure = {
            "root_path": str(self.local_path),
            "has_tests": self._has_test_directory(),
            "has_docs": self._has_docs_directory(),
            "config_files": self._find_config_files(),
            "entry_points": self._find_entry_points(),
        }
        
        return structure
    
    def _has_test_directory(self) -> bool:
        """Check if repository has a test directory."""
        if not self.local_path:
            return False
        
        test_dirs = ["test", "tests", "spec", "specs", "__tests__"]
        for test_dir in test_dirs:
            if (self.local_path / test_dir).exists():
                return True
        return False
    
    def _has_docs_directory(self) -> bool:
        """Check if repository has a documentation directory."""
        if not self.local_path:
            return False
        
        doc_dirs = ["docs", "doc", "documentation"]
        for doc_dir in doc_dirs:
            if (self.local_path / doc_dir).exists():
                return True
        return False
    
    def _find_config_files(self) -> List[str]:
        """Find configuration files in the repository."""
        if not self.local_path:
            return []
        
        config_patterns = [
            "package.json", "requirements.txt", "pyproject.toml", "setup.py",
            "Dockerfile", "docker-compose.yml", ".env.example", "README.md",
            "pom.xml", "build.gradle", "Cargo.toml", "go.mod"
        ]
        
        found_configs = []
        for config in config_patterns:
            if (self.local_path / config).exists():
                found_configs.append(config)
        
        return found_configs
    
    def _find_entry_points(self) -> List[str]:
        """Find potential entry points in the repository."""
        if not self.local_path:
            return []
        
        entry_patterns = ["main.py", "app.py", "index.js", "index.ts", "main.go", "Main.java"]
        entry_points = []
        
        for root, dirs, files in os.walk(self.local_path):
            # Skip .git and node_modules
            dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__"}]
            
            for entry in entry_patterns:
                if entry in files:
                    full_path = Path(root) / entry
                    relative_path = full_path.relative_to(self.local_path)
                    entry_points.append(str(relative_path))
        
        return entry_points
    
    def extract_code_context(self, file_path: str) -> str:
        """Extract code content from a specific file for LLM processing."""
        if not self.local_path:
            return ""
        
        full_path = self.local_path / file_path
        if not full_path.exists():
            return f"# File not found: {file_path}"
        
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            return f"# Error reading file: {str(e)}"
    
    def get_all_classes(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Extract all class names from Python and Java files in the repository.
        
        Returns:
            Dictionary mapping file paths to lists of class information:
            {
                "src/models.py": [
                    {"name": "User", "line": 10, "methods": ["__init__", "save"]},
                    {"name": "Post", "line": 25, "methods": ["publish"]}
                ]
            }
        """
        if not self.local_path:
            return {}
        
        classes_by_file = {}
        
        # Find all Python and Java files
        source_files = [f for f in self._list_files() if f.endswith('.py') or f.endswith('.java')]
        
        for file_path in source_files:
            try:
                if file_path.endswith('.py'):
                    classes = self._extract_python_classes(file_path)
                elif file_path.endswith('.java'):
                    classes = self._extract_java_classes(file_path)
                else:
                    continue
                
                if classes:
                    classes_by_file[file_path] = classes
                    
            except Exception as e:
                # Skip files that can't be parsed
                continue
        
        return classes_by_file
    
    def _extract_python_classes(self, file_path: str) -> List[Dict[str, Any]]:
        """Extract classes from a Python file."""
        import ast
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):  # Error message
            return []
        
        try:
            tree = ast.parse(content)
            classes = []
            
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    # Extract method names from the class
                    methods = [
                        method.name 
                        for method in node.body 
                        if isinstance(method, ast.FunctionDef)
                    ]
                    
                    classes.append({
                        "name": node.name,
                        "line": node.lineno,
                        "methods": methods,
                        "bases": [self._get_base_name(base) for base in node.bases],
                        "language": "Python",
                    })
            
            return classes
        except (SyntaxError, Exception):
            return []
    
    def _extract_java_classes(self, file_path: str) -> List[Dict[str, Any]]:
        """Extract classes from a Java file using regex patterns."""
        import re
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):  # Error message
            return []
        
        classes = []
        lines = content.split('\n')
        
        # Pattern for class declaration
        class_pattern = re.compile(
            r'^\s*(public|private|protected)?\s*(static)?\s*(abstract|final)?\s*class\s+(\w+)'
            r'(\s+extends\s+(\w+))?(\s+implements\s+([\w\s,]+))?'
        )
        
        # Pattern for method declaration
        method_pattern = re.compile(
            r'^\s*(public|private|protected)?\s*(static)?\s*(final)?\s*'
            r'(\w+(<[\w\s,]+>)?)\s+(\w+)\s*\([^)]*\)'
        )
        
        current_class = None
        brace_count = 0
        in_class = False
        
        for line_num, line in enumerate(lines, 1):
            # Check for class declaration
            class_match = class_pattern.search(line)
            if class_match and not in_class:
                class_name = class_match.group(4)
                extends = class_match.group(6) if class_match.group(6) else None
                
                current_class = {
                    "name": class_name,
                    "line": line_num,
                    "methods": [],
                    "bases": [extends] if extends else [],
                    "language": "Java",
                }
                in_class = True
                classes.append(current_class)
            
            # Track braces to know when we exit the class
            if in_class:
                brace_count += line.count('{') - line.count('}')
                
                # Check for method declaration within the class
                if current_class and brace_count > 0:
                    method_match = method_pattern.search(line)
                    if method_match:
                        method_name = method_match.group(6)
                        # Skip constructor (same name as class)
                        if method_name != current_class["name"]:
                            current_class["methods"].append(method_name)
                
                # Exit class when braces balance
                if brace_count == 0:
                    in_class = False
                    current_class = None
        
        return classes
    
    def get_class_methods(self, class_name: str) -> Dict[str, Any]:
        """
        Get all methods of a specific class by name (supports Python and Java).
        
        Args:
            class_name: Name of the class to search for
            
        Returns:
            Dictionary with class information and methods:
            {
                "class_name": "User",
                "file_path": "src/models.py",
                "line": 10,
                "language": "Python",
                "methods": [
                    {"name": "__init__", "line": 11, "args": ["self", "name"]},
                    {"name": "save", "line": 15, "args": ["self"]}
                ],
                "found": True
            }
        """
        if not self.local_path:
            return {"found": False, "error": "No repository loaded"}
        
        # Find all Python and Java files
        source_files = [f for f in self._list_files() if f.endswith('.py') or f.endswith('.java')]
        
        for file_path in source_files:
            try:
                if file_path.endswith('.py'):
                    result = self._get_python_class_methods(file_path, class_name)
                elif file_path.endswith('.java'):
                    result = self._get_java_class_methods(file_path, class_name)
                else:
                    continue
                
                if result and result.get('found'):
                    return result
                    
            except Exception:
                continue
        
        return {
            "found": False,
            "class_name": class_name,
            "error": f"Class '{class_name}' not found in repository"
        }
    
    def _get_python_class_methods(self, file_path: str, class_name: str) -> Optional[Dict[str, Any]]:
        """Get methods from a Python class."""
        import ast
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):
            return None
        
        try:
            tree = ast.parse(content)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    # Found the class! Extract all methods
                    methods = []
                    
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            # Get function arguments
                            args = [arg.arg for arg in item.args.args]
                            
                            # Get docstring if available
                            docstring = ast.get_docstring(item)
                            
                            methods.append({
                                "name": item.name,
                                "line": item.lineno,
                                "args": args,
                                "docstring": docstring,
                                "is_async": isinstance(item, ast.AsyncFunctionDef),
                                "decorators": [self._get_decorator_name(dec) for dec in item.decorator_list],
                            })
                    
                    return {
                        "found": True,
                        "class_name": class_name,
                        "file_path": file_path,
                        "line": node.lineno,
                        "language": "Python",
                        "methods": methods,
                        "docstring": ast.get_docstring(node),
                        "bases": [self._get_base_name(base) for base in node.bases],
                    }
        except (SyntaxError, Exception):
            pass
        
        return None
    
    def _get_java_class_methods(self, file_path: str, class_name: str) -> Optional[Dict[str, Any]]:
        """Get methods from a Java class."""
        import re
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):
            return None
        
        lines = content.split('\n')
        
        # Pattern for class declaration
        class_pattern = re.compile(
            r'^\s*(public|private|protected)?\s*(static)?\s*(abstract|final)?\s*class\s+(\w+)'
        )
        
        # Pattern for method declaration (more comprehensive)
        method_pattern = re.compile(
            r'^\s*(public|private|protected)?\s*(static)?\s*(final|abstract|synchronized)?\s*'
            r'(<[\w\s,<>]+>\s+)?'  # Generic type parameters
            r'([\w\[\]<>]+)\s+'  # Return type
            r'(\w+)\s*'  # Method name
            r'\(([^)]*)\)'  # Parameters
        )
        
        in_target_class = False
        class_line = 0
        methods = []
        brace_count = 0
        extends_from = []
        
        for line_num, line in enumerate(lines, 1):
            class_match = class_pattern.search(line)
            if class_match and class_match.group(4) == class_name:
                in_target_class = True
                class_line = line_num
                # Try to find extends clause
                extends_match = re.search(r'extends\s+(\w+)', line)
                if extends_match:
                    extends_from.append(extends_match.group(1))
            
            if in_target_class:
                brace_count += line.count('{') - line.count('}')
                
                if brace_count > 0:
                    method_match = method_pattern.search(line)
                    if method_match:
                        method_name = method_match.group(6)
                        params_str = method_match.group(7) if method_match.group(7) else ""
                        return_type = method_match.group(5)
                        modifiers = []
                        
                        # Skip constructor
                        if method_name == class_name:
                            continue
                        
                        # Extract modifiers
                        if method_match.group(1):
                            modifiers.append(method_match.group(1))
                        if method_match.group(2):
                            modifiers.append(method_match.group(2))
                        if method_match.group(3):
                            modifiers.append(method_match.group(3))
                        
                        # Parse parameters
                        params = []
                        if params_str.strip():
                            for param in params_str.split(','):
                                param = param.strip()
                                if param:
                                    # Extract parameter name (last word)
                                    parts = param.split()
                                    if parts:
                                        params.append(parts[-1])
                        
                        methods.append({
                            "name": method_name,
                            "line": line_num,
                            "args": params,
                            "return_type": return_type,
                            "modifiers": modifiers,
                            "signature": line.strip(),
                        })
                
                if brace_count == 0 and methods:
                    # Exited the class
                    return {
                        "found": True,
                        "class_name": class_name,
                        "file_path": file_path,
                        "line": class_line,
                        "language": "Java",
                        "methods": methods,
                        "bases": extends_from,
                    }
        
        return None
    
    def get_class_code(self, class_name: str) -> Dict[str, Any]:
        """
        Get the complete source code of a file containing a specific class (supports Python and Java).
        
        Args:
            class_name: Name of the class to search for
            
        Returns:
            Dictionary with file information and code:
            {
                "found": True,
                "class_name": "User",
                "file_path": "src/models.py",
                "language": "Python",
                "line_start": 10,
                "line_end": 25,
                "code": "class User:\n    def __init__(self):\n        ...",
                "full_file_code": "# Complete file contents..."
            }
        """
        if not self.local_path:
            return {"found": False, "error": "No repository loaded"}
        
        # Find all Python and Java files
        source_files = [f for f in self._list_files() if f.endswith('.py') or f.endswith('.java')]
        
        for file_path in source_files:
            try:
                if file_path.endswith('.py'):
                    result = self._get_python_class_code(file_path, class_name)
                elif file_path.endswith('.java'):
                    result = self._get_java_class_code(file_path, class_name)
                else:
                    continue
                
                if result and result.get('found'):
                    return result
                    
            except Exception:
                continue
        
        return {
            "found": False,
            "class_name": class_name,
            "error": f"Class '{class_name}' not found in repository"
        }
    
    def _get_python_class_code(self, file_path: str, class_name: str) -> Optional[Dict[str, Any]]:
        """Get source code of a Python class."""
        import ast
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):
            return None
        
        try:
            tree = ast.parse(content)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    # Found the class! Extract its source code
                    lines = content.split('\n')
                    
                    # Find the end of the class definition
                    class_start = node.lineno - 1  # 0-indexed
                    class_end = node.end_lineno if hasattr(node, 'end_lineno') else len(lines)
                    
                    class_code = '\n'.join(lines[class_start:class_end])
                    
                    return {
                        "found": True,
                        "class_name": class_name,
                        "file_path": file_path,
                        "language": "Python",
                        "line_start": node.lineno,
                        "line_end": class_end,
                        "code": class_code,
                        "full_file_code": content,
                    }
        except (SyntaxError, Exception):
            pass
        
        return None
    
    def _get_java_class_code(self, file_path: str, class_name: str) -> Optional[Dict[str, Any]]:
        """Get source code of a Java class."""
        import re
        
        content = self.extract_code_context(file_path)
        if content.startswith("#"):
            return None
        
        lines = content.split('\n')
        
        # Pattern for class declaration
        class_pattern = re.compile(
            r'^\s*(public|private|protected)?\s*(static)?\s*(abstract|final)?\s*class\s+(\w+)'
        )
        
        in_target_class = False
        class_start = 0
        class_end = 0
        brace_count = 0
        found_opening_brace = False
        
        for line_num, line in enumerate(lines, 1):
            class_match = class_pattern.search(line)
            if class_match and class_match.group(4) == class_name and not in_target_class:
                in_target_class = True
                class_start = line_num
            
            if in_target_class:
                # Count braces
                open_braces = line.count('{')
                close_braces = line.count('}')
                
                if open_braces > 0:
                    found_opening_brace = True
                
                brace_count += open_braces - close_braces
                
                # When braces balance and we've found at least one opening brace
                if found_opening_brace and brace_count == 0:
                    # Found the end of the class
                    class_end = line_num
                    class_code = '\n'.join(lines[class_start-1:class_end])
                    
                    return {
                        "found": True,
                        "class_name": class_name,
                        "file_path": file_path,
                        "language": "Java",
                        "line_start": class_start,
                        "line_end": class_end,
                        "code": class_code,
                        "full_file_code": content,
                    }
        
        return None
    
    def _get_base_name(self, base_node) -> str:
        """Extract base class name from AST node."""
        import ast
        if isinstance(base_node, ast.Name):
            return base_node.id
        elif isinstance(base_node, ast.Attribute):
            return f"{base_node.value.id}.{base_node.attr}" if hasattr(base_node.value, 'id') else base_node.attr
        return str(base_node)
    
    def _get_decorator_name(self, decorator_node) -> str:
        """Extract decorator name from AST node."""
        import ast
        if isinstance(decorator_node, ast.Name):
            return decorator_node.id
        elif isinstance(decorator_node, ast.Attribute):
            return decorator_node.attr
        elif isinstance(decorator_node, ast.Call):
            if isinstance(decorator_node.func, ast.Name):
                return decorator_node.func.id
            elif isinstance(decorator_node.func, ast.Attribute):
                return decorator_node.func.attr
        return "decorator"
    
    def cleanup(self):
        """Remove the cloned repository from disk."""
        if self.local_path and self.local_path.exists() and self.is_cloned:
            try:
                shutil.rmtree(self.local_path)
                print(f"✓ Cleaned up: {self.local_path}")
                return True
            except Exception as e:
                print(f"✗ Cleanup failed: {str(e)}")
                return False
        return False
