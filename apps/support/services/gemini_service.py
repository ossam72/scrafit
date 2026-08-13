import json
import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class GeminiService:
    """
    Fournisseur IA de secours (fallback). Utilisé uniquement si Groq
    échoue (quota 429, timeout, panne) — que ce soit en génération
    libre ou en tool calling.
    """

    CHAT_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    CHAT_MODEL = "gemini-2.0-flash"

    def __init__(self):
        self.api_key = getattr(settings, "GEMINI_API_KEY", "")

    @property
    def headers(self):
        return {"Content-Type": "application/json"}

    def _build_contents(self, system_prompt, conversation_history, user_message):
        """Convertit l'historique au format Gemini (role user/model)."""
        contents = []

        for turn in conversation_history:
            role = "model" if turn["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": turn["content"]}]})

        # Gemini n'a pas de rôle "system" natif dans ce format : on le
        # préfixe au tout premier message envoyé.
        prefix = f"{system_prompt}\n\n" if not contents else ""
        contents.append({"role": "user", "parts": [{"text": f"{prefix}{user_message}"}]})

        return contents

    def _post(self, payload, timeout=15):
        url = self.CHAT_URL.format(model=self.CHAT_MODEL)

        try:
            response = requests.post(
                url,
                headers=self.headers,
                params={"key": self.api_key},
                json=payload,
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException:
            logger.exception("Erreur appel Gemini.")
            return None

    def generate_reply(self, system_prompt, conversation_history, user_message):
        """Génération libre, sans outils. Retourne None en cas d'échec."""

        if not self.api_key:
            return None

        payload = {
            "contents": self._build_contents(system_prompt, conversation_history, user_message),
            "generationConfig": {"temperature": 0.6, "maxOutputTokens": 400},
        }

        data = self._post(payload)

        try:
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (TypeError, KeyError, IndexError):
            return None

    def chat_with_tools(self, system_prompt, conversation_history, user_message, tools):
        """
        Tool calling façon Gemini. `tools` est au format OpenAI/Groq
        (celui utilisé dans ai_router.TOOLS) — converti ici au format
        Gemini. Retourne un dict compatible avec ce que ai_router
        attend de Groq : {"tool_calls": [...]} ou {"content": "..."}.
        """

        if not self.api_key:
            return None

        function_declarations = [
            {
                "name": t["function"]["name"],
                "description": t["function"]["description"],
                "parameters": t["function"]["parameters"],
            }
            for t in tools
            if t.get("type") == "function"
        ]

        payload = {
            "contents": self._build_contents(system_prompt, conversation_history, user_message),
            "tools": [{"function_declarations": function_declarations}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 400},
        }

        data = self._post(payload)

        if not data:
            return None

        try:
            parts = data["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError):
            return None

        for part in parts:
            if "functionCall" in part:
                fn = part["functionCall"]
                return {
                    "tool_calls": [{
                        "function": {
                            "name": fn.get("name"),
                            "arguments": json.dumps(fn.get("args", {})),
                        }
                    }]
                }

        for part in parts:
            if "text" in part:
                return {"content": part["text"].strip()}

        return None


gemini_service = GeminiService()