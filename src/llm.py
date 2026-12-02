"""Fabrique du modèle de chat (fournisseur interchangeable) + compteur d'appels et de tokens.

Le fournisseur et le modèle sont lus dans .env (LLM_PROVIDER, LLM_MODEL) ;
la clé API est lue par le paquet du fournisseur (ex. OPENAI_API_KEY).
"""
from pathlib import Path
from typing import Any

from langchain.chat_models import init_chat_model
from langchain_community.cache import SQLiteCache
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel

from src.config import LLM_CACHE_DIR, LLM_MODEL, LLM_PROVIDER, LLM_TEMPERATURE


class CompteurLLM(BaseCallbackHandler):
    """Compte les appels au modèle de chat et les tokens consommés (via usage_metadata)."""

    def __init__(self):
        self.appels = 0
        self.tokens_entree = 0
        self.tokens_sortie = 0

    @property
    def tokens(self) -> int:
        return self.tokens_entree + self.tokens_sortie

    def on_chat_model_start(self, serialized: dict, messages: list, **kwargs: Any) -> None:
        self.appels += 1

    def on_llm_end(self, response, **kwargs: Any) -> None:
        for generations in response.generations:
            for g in generations:
                usage = getattr(getattr(g, "message", None), "usage_metadata", None) or {}
                self.tokens_entree += usage.get("input_tokens", 0)
                self.tokens_sortie += usage.get("output_tokens", 0)


def creer_llm(cache_nom: str | None = "llm_cache") -> BaseChatModel:
    """Crée le modèle de chat configuré (température 0).

    cache_nom : nom du fichier SQLite de cache dans llm_cache/ (None = pas de cache).
    Un même prompt déjà vu est alors relu sur disque au lieu d'être refacturé.
    """
    if not LLM_PROVIDER or not LLM_MODEL:
        raise RuntimeError("LLM non configuré : renseigner LLM_PROVIDER et LLM_MODEL dans .env "
                           "(voir .env.example).")
    kwargs = {}
    if cache_nom:
        Path(LLM_CACHE_DIR).mkdir(exist_ok=True)
        kwargs["cache"] = SQLiteCache(database_path=str(LLM_CACHE_DIR / f"{cache_nom}.sqlite"))
    return init_chat_model(LLM_MODEL, model_provider=LLM_PROVIDER, temperature=LLM_TEMPERATURE, **kwargs)
