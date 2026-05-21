import os
import ollama
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()


class LLMClient:
    @staticmethod
    def list_local_models():
        try:
            result = ollama.list()
            # New ollama lib returns ListResponse object with .models attr
            if hasattr(result, 'models'):
                return [m.model for m in result.models]
            # Older versions returned a dict
            return [m['name'] for m in result.get('models', [])]
        except Exception as e:
            print(f"Error listing local models: {e}")
            return []

    @staticmethod
    def list_internet_models():
        return ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-1.0-pro"]

    def __init__(self, provider="ollama", model_name="llama3"):
        self.provider = provider
        self.model_name = model_name

        if provider == "gemini":
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError("GOOGLE_API_KEY not found in environment")
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(model_name)

    def generate_script(self, task: str, site_context: str):
        prompt = f"""
You are an expert Playwright automation engineer.
Generate a Python Playwright script for the following task:

TASK: {task}

SITE CONTEXT (HTML Structure):
```html
{site_context}
```

REQUIREMENTS:
1. Use async Playwright.
2. Include necessary imports.
3. Add comments explaining each step.
4. The script should be ready to run.
5. Ensure the script navigates to the target URL (passed as context).

Return ONLY the python code block.
"""

        if self.provider == "ollama":
            response = ollama.chat(model=self.model_name, messages=[
                {'role': 'user', 'content': prompt}
            ])
            return response['message']['content']

        elif self.provider == "gemini":
            response = self.model.generate_content(prompt)
            return response.text

        else:
            raise ValueError(f"Unknown provider: {self.provider}")
