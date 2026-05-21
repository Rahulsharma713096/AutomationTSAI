"""Tests for app/llm_client.py"""

from unittest.mock import patch, MagicMock
import pytest
from app.llm_client import LLMClient


class TestListLocalModels:
    """Tests for LLMClient.list_local_models()."""

    @patch("app.llm_client.ollama")
    def test_list_models_new_api(self, mock_ollama):
        """New ollama API (ListResponse object with .models attr)."""
        mock_model = MagicMock()
        mock_model.model = "llama3:latest"

        mock_response = MagicMock()
        mock_response.models = [mock_model]
        mock_ollama.list.return_value = mock_response

        models = LLMClient.list_local_models()
        assert models == ["llama3:latest"]

    @patch("app.llm_client.ollama")
    def test_list_models_new_api_multiple(self, mock_ollama):
        """New API with multiple models."""
        mock_model1 = MagicMock()
        mock_model1.model = "llama3:latest"
        mock_model2 = MagicMock()
        mock_model2.model = "qwen2.5:latest"

        mock_response = MagicMock()
        mock_response.models = [mock_model1, mock_model2]
        mock_ollama.list.return_value = mock_response

        models = LLMClient.list_local_models()
        assert models == ["llama3:latest", "qwen2.5:latest"]

    @patch("app.llm_client.ollama")
    def test_list_models_old_api(self, mock_ollama):
        """Old ollama API (dict with 'models' key)."""
        mock_ollama.list.return_value = {
            "models": [{"name": "llama3:latest"}, {"name": "mistral:latest"}]
        }

        models = LLMClient.list_local_models()
        assert models == ["llama3:latest", "mistral:latest"]

    @patch("app.llm_client.ollama")
    def test_list_models_empty(self, mock_ollama):
        """No models installed returns empty list."""
        mock_response = MagicMock()
        mock_response.models = []
        mock_ollama.list.return_value = mock_response

        models = LLMClient.list_local_models()
        assert models == []

    @patch("app.llm_client.ollama")
    def test_list_models_connection_error(self, mock_ollama):
        """Ollama not running should return empty list without crashing."""
        mock_ollama.list.side_effect = ConnectionError("Failed to connect")

        models = LLMClient.list_local_models()
        assert models == []


class TestListInternetModels:
    """Tests for LLMClient.list_internet_models()."""

    def test_list_internet_models_returns_list(self):
        """Should return a list of model names."""
        models = LLMClient.list_internet_models()
        assert isinstance(models, list)
        assert len(models) > 0
        assert all(isinstance(m, str) for m in models)

    def test_list_internet_models_contains_gemini(self):
        """Should contain Gemini models."""
        models = LLMClient.list_internet_models()
        assert any("gemini" in m.lower() for m in models)


class TestLLMClientInit:
    """Tests for LLMClient.__init__()."""

    def test_default_provider_and_model(self):
        """Default should be ollama with llama3."""
        client = LLMClient()
        assert client.provider == "ollama"
        assert client.model_name == "llama3"

    def test_gemini_provider_missing_api_key(self, monkeypatch):
        """Gemini without API key should raise ValueError."""
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        with pytest.raises(ValueError, match="GOOGLE_API_KEY not found"):
            LLMClient(provider="gemini", model_name="gemini-1.5-flash")

    def test_gemini_provider_with_api_key(self, monkeypatch):
        """Gemini with API key should initialize successfully."""
        monkeypatch.setenv("GOOGLE_API_KEY", "test-key-123")
        client = LLMClient(provider="gemini", model_name="gemini-1.5-flash")
        assert client.provider == "gemini"
        assert client.model_name == "gemini-1.5-flash"
        monkeypatch.delenv("GOOGLE_API_KEY")


class TestGenerateScript:
    """Tests for LLMClient.generate_script()."""

    @patch("app.llm_client.ollama")
    def test_generate_script_ollama(self, mock_ollama):
        """Ollama generate should return extracted script content."""
        mock_ollama.chat.return_value = {
            "message": {"content": "```python\nprint('hello')\n```"}
        }

        client = LLMClient(provider="ollama", model_name="llama3")
        result = client.generate_script(
            task="Click the login button",
            site_context="<html><body><button>Login</button></body></html>"
        )

        mock_ollama.chat.assert_called_once()
        assert "print('hello')" in result

    @patch("app.llm_client.genai")
    def test_generate_script_gemini(self, mock_genai, monkeypatch):
        """Gemini generate should return text response."""
        monkeypatch.setenv("GOOGLE_API_KEY", "test-key-123")

        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "```python\nprint('gemini test')\n```"
        mock_model.generate_content.return_value = mock_response
        mock_genai.GenerativeModel.return_value = mock_model

        client = LLMClient(provider="gemini", model_name="gemini-1.5-flash")
        result = client.generate_script(
            task="Test login",
            site_context="<html></html>"
        )

        assert "print('gemini test')" in result
        monkeypatch.delenv("GOOGLE_API_KEY")

    def test_generate_script_unknown_provider(self):
        """Unknown provider should raise ValueError."""
        client = LLMClient(provider="unknown_provider")
        with pytest.raises(ValueError, match="Unknown provider"):
            client.generate_script("task", "context")
