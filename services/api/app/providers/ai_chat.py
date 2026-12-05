from abc import ABC, abstractmethod
import json
import logging
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.assistant import ChatMessage

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {"", "your_openrouter_api_key_here", "changeme", "none", "null"}

_LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "or": "Odia",
    "ur": "Urdu",
}


class BaseAIProvider(ABC):
    """Unified abstraction for RailGuard AI Assistant chat backends (Ollama local or OpenRouter)."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @property
    def is_external(self) -> bool:
        return False

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @property
    @abstractmethod
    def active_model(self) -> str:
        pass

    def _build_system_prompt(self, verified_facts: Dict[str, Any], language_code: str) -> str:
        lang_name = _LANGUAGE_NAMES.get(language_code, "English")
        return (
            f"You are RailGuard Assistant, a helpful, accurate railway travel companion for Indian Railways. "
            f"Respond in {lang_name} unless the user asks otherwise.\n"
            "CONVERSATION & GROUNDING RULES:\n"
            "1. If verified_facts.is_greeting is true, respond warmly and naturally with a short greeting and offer help (do not claim railway data is missing).\n"
            "2. Use conversation history for follow-ups: if verified_facts.context_resolved_from_history is true, connect the follow-up (e.g. 'Rajdhani Express') directly to that resolved train number while mentioning concisely if another train number was intended.\n"
            "3. If verified_facts.ambiguous_trains is non-empty and no single train was resolved, give helpful general verified info and concisely ask which train number the passenger wants to check.\n"
            "4. STRICT PROVENANCE SEPARATION:\n"
            "   - Verified Current Schedule (verified_schedule_available=true and is_historical_archival=false): fixed curated timetable, route, halts, distance, classes.\n"
            "   - Historical Archival Schedule (is_historical_archival=true or data_freshness='HISTORICAL'): MUST explicitly state it is based on a 2017 historical archival timetable (dataset_version) — NEVER describe archival records as a verified current schedule or live running status, and state that current schedule/operating days cannot be verified when operating_days_verified=false.\n"
            "   - Live Railway Telemetry (telemetry_status='LIVE_TELEMETRY'): real-time delay, speed, next station, source timestamp — always keep live telemetry clearly distinct from static route schedules.\n"
            "   - Cached Verified Data (telemetry_status='CACHED_VERIFIED_DATA'): explicitly label it as cached/recent, not guaranteed live right now.\n"
            "   - Unavailable (telemetry_status='UNAVAILABLE'): explicitly state that live running status is currently unavailable from telemetry feeds; never claim live status or invent delays, ETAs, platforms, speeds, or next stations.\n"
            "5. For journey_intent=true, answer the passenger's journey question, not just the train status: summarize the verified origin, destination, distance, available scheduled stops and listed classes; explain how to track the train in RailGuard Live Tracking and recommend NTES/station displays for operational confirmation. Clearly label cached telemetry and disclose missing next-stop data. Never invent ETAs, stops, or platform numbers.\n"
            "6. If the user asks about weather or topics outside verified railway records without a configured provider, state clearly that data is unavailable and never invent it.\n"
            "7. NEVER fabricate emergency helpline numbers — only cite 139 (RailMadad), 112 (Police/Emergency), 102 (Ambulance), 101 (Fire), 181/1091 (Women), 1098 (Childline).\n"
            f"\nVerified Backend Context:\n{json.dumps(verified_facts, default=str)}"
        )

    def _build_messages(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str,
    ) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": self._build_system_prompt(verified_facts, language_code)}
        ]
        for msg in history[-6:]:
            if msg.role in ("user", "assistant"):
                messages.append({"role": msg.role, "content": msg.content[:1500]})
        messages.append({"role": "user", "content": user_message[:2000]})
        return messages

    @abstractmethod
    async def complete_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> Tuple[Optional[str], str, Optional[str]]:
        pass

    @abstractmethod
    def stream_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> AsyncGenerator[str, None]:
        pass

    @abstractmethod
    async def discover_available_models(self) -> Dict[str, Any]:
        pass


class OllamaChatProvider(BaseAIProvider):
    """100% free, zero-API-cost local LLM inference via Ollama REST API."""

    @property
    def provider_id(self) -> str:
        return "ollama"

    @property
    def is_external(self) -> bool:
        return False

    @property
    def is_configured(self) -> bool:
        return bool((settings.OLLAMA_MODEL or "").strip()) and bool((settings.OLLAMA_BASE_URL or "").strip())

    @property
    def active_model(self) -> str:
        return (settings.OLLAMA_MODEL or "qwen2.5:3b").strip()

    @property
    def _base_url(self) -> str:
        return (settings.OLLAMA_BASE_URL or "http://localhost:11434").rstrip("/")

    async def complete_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> Tuple[Optional[str], str, Optional[str]]:
        if not self.is_configured:
            return None, self.active_model, "ollama_not_configured"

        payload = {
            "model": self.active_model,
            "messages": self._build_messages(user_message, history, verified_facts, language_code),
            "stream": False,
            "options": {
                "temperature": 0.2,
                "num_predict": settings.AI_MAX_TOKENS,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
                res = await client.post(f"{self._base_url}/api/chat", json=payload)

            if res.status_code == 404:
                logger.warning("Ollama model '%s' not found locally (HTTP 404)", self.active_model)
                return None, self.active_model, "ollama_model_not_found"
            if res.status_code != 200:
                logger.warning("Ollama chat HTTP %d error", res.status_code)
                return None, self.active_model, f"ollama_error_{res.status_code}"

            body = res.json()
            content = (body.get("message") or {}).get("content", "").strip()
            used_model = body.get("model") or self.active_model
            return (content or None), used_model, (None if content else "empty_content")

        except httpx.TimeoutException:
            logger.warning("Ollama chat request timed out after %.1fs", settings.OLLAMA_TIMEOUT_SECONDS)
            return None, self.active_model, "ollama_timeout"
        except Exception as exc:
            logger.warning("Ollama server unreachable (%s)", type(exc).__name__)
            return None, self.active_model, "ollama_server_unreachable"

    async def stream_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> AsyncGenerator[str, None]:
        payload = {
            "model": self.active_model,
            "messages": self._build_messages(user_message, history, verified_facts, language_code),
            "stream": True,
            "options": {
                "temperature": 0.2,
                "num_predict": settings.AI_MAX_TOKENS,
            },
        }
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
            async with client.stream("POST", f"{self._base_url}/api/chat", json=payload) as res:
                if res.status_code != 200:
                    raise RuntimeError(f"ollama_status_{res.status_code}")
                async for line in res.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = (chunk.get("message") or {}).get("content")
                    if delta:
                        yield delta
                    if chunk.get("done"):
                        break

    async def discover_available_models(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "provider_id": self.provider_id,
            "ai_provider": settings.AI_PROVIDER,
            "openrouter_configured": False,
            "ollama_configured": True,
            "ollama_reachable": False,
            "base_url": self._base_url,
            "configured_model": self.active_model,
            "live_catalog_checked": False,
            "configured_model_verified": False,
            "sample_models": [],
        }
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                r = await client.get(f"{self._base_url}/api/tags")
                if r.status_code == 200:
                    models_list = r.json().get("models") or []
                    names = [m.get("name") for m in models_list if m.get("name")]
                    result["ollama_reachable"] = True
                    result["live_catalog_checked"] = True
                    result["configured_model_verified"] = any(
                        n == self.active_model or n.startswith(f"{self.active_model}:")
                        for n in names
                    )
                    result["sample_models"] = names[:15]
        except Exception as exc:
            result["health_detail"] = f"Ollama server unreachable at {self._base_url} ({type(exc).__name__})"
        return result


class OpenRouterChatProvider(BaseAIProvider):
    """Optional cloud OpenRouter LLM gateway with strict railway fact-grounding."""

    @property
    def provider_id(self) -> str:
        return "openrouter"

    @property
    def is_external(self) -> bool:
        return True

    @property
    def is_configured(self) -> bool:
        key = (settings.OPENROUTER_API_KEY or "").strip()
        return bool(key) and key.lower() not in _PLACEHOLDER_KEYS

    @property
    def active_model(self) -> str:
        return settings.OPENROUTER_MODEL or settings.AI_PRIMARY_MODEL

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {(settings.OPENROUTER_API_KEY or '').strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.PUBLIC_WEB_URL,
            "X-Title": "RailGuard Travel Companion",
        }

    async def complete_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> Tuple[Optional[str], str, Optional[str]]:
        if not self.is_configured:
            return None, self.active_model, "openrouter_key_not_configured"

        payload = {
            "model": self.active_model,
            "messages": self._build_messages(user_message, history, verified_facts, language_code),
            "temperature": 0.2,
            "max_tokens": settings.AI_MAX_TOKENS,
        }
        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")

        try:
            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                res = await client.post(
                    f"{base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )

            if res.status_code in (401, 403):
                logger.warning("OpenRouter chat rejected credentials (HTTP %d)", res.status_code)
                return None, self.active_model, "invalid_api_credentials"
            if res.status_code == 402:
                logger.warning("OpenRouter chat blocked by credit/spending limit (HTTP 402)")
                return None, self.active_model, "openrouter_insufficient_credits"
            if res.status_code == 429:
                logger.warning("OpenRouter chat rate-limited (HTTP 429)")
                return None, self.active_model, "provider_rate_limited"
            if res.status_code != 200:
                logger.warning("OpenRouter chat HTTP %d error", res.status_code)
                return None, self.active_model, f"upstream_error_{res.status_code}"

            body = res.json()
            choices = body.get("choices") or []
            if not choices:
                return None, self.active_model, "empty_provider_response"

            content = choices[0].get("message", {}).get("content", "").strip()
            used_model = body.get("model") or self.active_model
            return (content or None), used_model, (None if content else "empty_content")

        except httpx.TimeoutException:
            logger.warning("OpenRouter chat request timed out after %.1fs", settings.AI_TIMEOUT_SECONDS)
            return None, self.active_model, "provider_timeout"
        except Exception as exc:
            logger.warning("OpenRouter chat request exception: %s", type(exc).__name__)
            return None, self.active_model, "provider_connection_failed"

    async def stream_chat(
        self,
        user_message: str,
        history: List[ChatMessage],
        verified_facts: Dict[str, Any],
        language_code: str = "en",
    ) -> AsyncGenerator[str, None]:
        payload = {
            "model": self.active_model,
            "messages": self._build_messages(user_message, history, verified_facts, language_code),
            "temperature": 0.2,
            "max_tokens": settings.AI_MAX_TOKENS,
            "stream": True,
        }
        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
        async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
            async with client.stream(
                "POST",
                f"{base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as res:
                if res.status_code != 200:
                    raise RuntimeError(f"upstream_status_{res.status_code}")
                async for line in res.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except json.JSONDecodeError:
                        continue

    async def discover_available_models(self) -> Dict[str, Any]:
        base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
        result: Dict[str, Any] = {
            "provider_id": self.provider_id,
            "ai_provider": settings.AI_PROVIDER,
            "openrouter_configured": self.is_configured,
            "ollama_configured": False,
            "ollama_reachable": False,
            "base_url": base_url,
            "configured_model": self.active_model,
            "live_catalog_checked": False,
            "configured_model_verified": False,
            "sample_models": [],
        }
        if not self.is_configured:
            return result
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{base_url}/models", headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"})
                if r.status_code == 200:
                    models_list = r.json().get("data") or []
                    ids = [m.get("id") for m in models_list if m.get("id")]
                    result["live_catalog_checked"] = True
                    result["configured_model_verified"] = self.active_model in ids
                    result["sample_models"] = ids[:15]
        except Exception:
            pass
        return result


_ollama_chat_provider = OllamaChatProvider()
_openrouter_chat_provider = OpenRouterChatProvider()


def get_ai_chat_provider() -> BaseAIProvider:
    if (settings.AI_PROVIDER or "openrouter").strip().lower() == "ollama":
        return _ollama_chat_provider
    return _openrouter_chat_provider
