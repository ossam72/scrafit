import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class GroqService:
    """
    Connexion à l'API Groq (Llama 3.3 pour le texte, Whisper pour la
    transcription vocale). Utilise l'endpoint compatible OpenAI de Groq.
    """

    CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
    TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"

    CHAT_MODEL = "llama-3.3-70b-versatile"
    WHISPER_MODEL = "whisper-large-v3"

    def __init__(self):
        self.api_key = getattr(settings, "GROQ_API_KEY", "")

    @property
    def headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate_reply(self, system_prompt, conversation_history, user_message):
        """
        conversation_history : liste de dicts {"role": "user"/"assistant", "content": "..."}
        Retourne None en cas d'échec (le code appelant doit prévoir un fallback).
        """

        if not self.api_key:
            return None

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": self.CHAT_MODEL,
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": 400,
        }

        try:
            response = requests.post(
                self.CHAT_URL,
                headers=self.headers,
                json=payload,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()

        except requests.RequestException:
            logger.exception("Erreur appel Groq (chat).")
            return None

    def chat_with_tools(self, system_prompt, conversation_history, user_message, tools):
        """
        Appelle Groq avec la liste d'outils disponibles (function calling).
        Retourne le message brut renvoyé par le modèle (dict avec
        éventuellement "tool_calls" ou "content"), ou None en cas d'échec.
        """

        if not self.api_key:
            return None

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": self.CHAT_MODEL,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": 0.3,
            "max_tokens": 400,
        }

        try:
            response = requests.post(
                self.CHAT_URL,
                headers=self.headers,
                json=payload,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]

        except requests.RequestException:
            logger.exception("Erreur appel Groq (tool calling).")
            return None

    def transcribe_audio(self, filepath):
        """
        Transcrit un fichier audio local (vocal WhatsApp) en texte français.
        Retourne None en cas d'échec.
        """

        if not self.api_key:
            return None

        try:
            with open(filepath, "rb") as f:
                files = {"file": (filepath, f)}
                data = {
                    "model": self.WHISPER_MODEL,
                    "language": "fr",
                }
                headers = {"Authorization": f"Bearer {self.api_key}"}

                response = requests.post(
                    self.TRANSCRIPTION_URL,
                    headers=headers,
                    data=data,
                    files=files,
                    timeout=30,
                )
                response.raise_for_status()
                return response.json().get("text", "").strip()

        except requests.RequestException:
            logger.exception("Erreur appel Groq (transcription).")
            return None

    def chat_with_tools_with_fallback(self, system_prompt, conversation_history, user_message, tools):
        """
        Essaie Groq en premier (tool calling). Si ça échoue (quota,
        timeout, panne), bascule sur Gemini avec les mêmes outils. Le
        client WhatsApp ne voit aucune différence.
        """
        raw = self.chat_with_tools(system_prompt, conversation_history, user_message, tools)
        if raw is not None:
            return raw

        logger.warning("Groq (tool calling) indisponible, bascule sur Gemini.")
        from .gemini_service import gemini_service
        return gemini_service.chat_with_tools(system_prompt, conversation_history, user_message, tools)


groq_service = GroqService()