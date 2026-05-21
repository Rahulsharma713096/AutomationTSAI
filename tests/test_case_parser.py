"""Tests for app/test_case_parser.py"""

import os
import tempfile
import pytest
import pandas as pd
from app.test_case_parser import parse_test_cases


class TestParseTestCases:
    """Test parsing Excel/CSV test case files."""

    def test_parse_csv_with_task_column(self):
        """CSV with explicit 'Task' column should parse correctly."""
        content = "ID,Task,Description\nT001,Login test,Test the login form\nT002,Signup test,Test user registration"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write(content)
            path = f.name
        try:
            result = parse_test_cases(path)
            assert len(result) == 2
            assert result[0]["Task"] == "Login test"
            assert result[1]["Task"] == "Signup test"
            assert result[0]["ID"] == "T001"
        finally:
            os.unlink(path)

    def test_parse_csv_with_description_column(self):
        """CSV with 'Description' but no 'Task' column should use Description as Task."""
        content = "ID,Description\n1,Login test\n2,Signup test"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write(content)
            path = f.name
        try:
            result = parse_test_cases(path)
            assert len(result) == 2
            assert result[0]["Task"] == "Login test"
            assert result[1]["Task"] == "Signup test"
        finally:
            os.unlink(path)

    def test_parse_csv_with_no_task_or_description(self):
        """CSV without Task/Description should use first column."""
        content = "Actions,Notes\nClick login,step 1\nFill form,step 2"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write(content)
            path = f.name
        try:
            result = parse_test_cases(path)
            assert len(result) == 2
            assert result[0]["Task"] == "Click login"
            assert result[1]["Task"] == "Fill form"
        finally:
            os.unlink(path)

    def test_parse_excel(self):
        """Excel file should parse correctly."""
        df = pd.DataFrame({"ID": ["1", "2"], "Task": ["Login", "Signup"]})
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            path = f.name
        try:
            df.to_excel(path, index=False)
            result = parse_test_cases(path)
            assert len(result) == 2
            assert result[0]["Task"] == "Login"
            assert result[1]["Task"] == "Signup"
        finally:
            os.unlink(path)

    def test_unsupported_format_raises_error(self):
        """Unsupported file format should raise ValueError."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("some data")
            path = f.name
        try:
            with pytest.raises(ValueError, match="Unsupported file format"):
                parse_test_cases(path)
        finally:
            os.unlink(path)

    def test_empty_csv_returns_empty_list(self):
        """CSV with only headers should return empty list."""
        content = "ID,Task\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write(content)
            path = f.name
        try:
            result = parse_test_cases(path)
            assert result == []
        finally:
            os.unlink(path)

    def test_file_not_found_raises(self):
        """Non-existent file should raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            parse_test_cases("/nonexistent/path/file.csv")
