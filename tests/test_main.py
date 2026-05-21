"""Tests for app/main.py utility functions."""

import os
import tempfile
import pytest
from app.main import (
    extract_code_block,
    ensure_dirs,
    BASE_DIR,
)


class TestExtractCodeBlock:
    """Tests for extract_code_block()."""

    def test_extract_python_block(self):
        """Extract code from ```python ... ``` block."""
        raw = "Some text\n```python\nprint('hello')\n```\nmore text"
        result = extract_code_block(raw)
        assert result == "print('hello')"

    def test_extract_generic_block(self):
        """Extract code from ``` ... ``` block."""
        raw = "```\nprint('hello')\n```"
        result = extract_code_block(raw)
        assert result == "print('hello')"

    def test_extract_no_block(self):
        """No code block - return stripped text."""
        raw = "  just some plain text  "
        result = extract_code_block(raw)
        assert result == "just some plain text"

    def test_extract_multiline_block(self):
        """Multi-line Python block."""
        raw = "```python\nimport os\n\ndef test():\n    pass\n```"
        result = extract_code_block(raw)
        assert "import os" in result
        assert "def test():" in result
        assert "pass" in result

    def test_extract_empty_string(self):
        """Empty string should return empty string."""
        assert extract_code_block("") == ""
        assert extract_code_block("   ") == ""


class TestEnsureDirs:
    """Tests for ensure_dirs()."""

    def test_ensure_dirs_creates_directories(self):
        """Should create all required directories."""
        from app.main import PLAYWRIGHT_TESTS_DIR, REPORTS_DIR, UPLOADS_DIR, GENERATED_CODE_DIR, LOGS_DIR
        dirs = [PLAYWRIGHT_TESTS_DIR, REPORTS_DIR, UPLOADS_DIR, GENERATED_CODE_DIR, LOGS_DIR]

        # Ensure they exist first
        ensure_dirs()

        for d in dirs:
            assert os.path.isdir(d), f"Directory {d} was not created"


class TestSaveReport:
    """Tests for save_report()."""

    def setup_method(self):
        """Ensure output directories exist."""
        from app.main import ensure_dirs
        ensure_dirs()

    def test_save_report_creates_file(self):
        """Save report should create a text file."""
        from app.main import save_report
        self.setup_method()

        report_path = save_report(
            task_id="test_001",
            task_desc="Login test",
            status="PASSED",
            output_file="test_001.py"
        )

        assert os.path.exists(report_path)
        with open(report_path) as f:
            content = f.read()
        assert "Task ID:     test_001" in content
        assert "Description: Login test" in content
        assert "Status:      PASSED" in content
        assert "Script:      test_001.py" in content

        # Clean up
        os.unlink(report_path)

    def test_save_report_with_error(self):
        """Save report with error should include error info."""
        from app.main import save_report
        self.setup_method()

        report_path = save_report(
            task_id="test_002",
            task_desc="Failed test",
            status="FAILED",
            output_file="test_002.py",
            error="Element not found"
        )

        assert os.path.exists(report_path)
        with open(report_path) as f:
            content = f.read()
        assert "Status:      FAILED" in content
        assert "Error:       Element not found" in content

        os.unlink(report_path)


class TestSaveLog:
    """Tests for save_log()."""

    def test_save_log_appends(self):
        """Save log should append to log file."""
        from app.main import save_log, LOGS_DIR

        log_path = os.path.join(LOGS_DIR, "automation.log")

        # Clean up
        if os.path.exists(log_path):
            os.unlink(log_path)

        save_log("Test entry 1")
        save_log("Test entry 2")

        assert os.path.exists(log_path)
        with open(log_path) as f:
            content = f.read()
        assert "Test entry 1" in content
        assert "Test entry 2" in content

        # Clean up
        os.unlink(log_path)
