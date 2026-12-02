"""Systèmes de référence : LLM seul et AI Agent (outils sans retrieval)."""
from langchain_core.messages import HumanMessage, SystemMessage

from src.agentic_rag import executer_graphe
from src.prompts import CONSIGNE_BASE, CONSIGNE_REPONSE
from src.schema import ReponseLLM


def llm_seul(requete: str, llm, config: dict | None = None) -> tuple[ReponseLLM, list[dict]]:
    """Le LLM répond sans aucune donnée du catalogue : il ne peut qu'inventer ids et prix."""
    messages = [SystemMessage(CONSIGNE_BASE), HumanMessage(f"{requete}\n\n{CONSIGNE_REPONSE}")]
    reponse = llm.with_structured_output(ReponseLLM).invoke(messages, config=config)
    return reponse, []


def ai_agent(requete: str, llm, config: dict | None = None) -> tuple[ReponseLLM, list[dict]]:
    """Même graphe que l'Agentic RAG, mais sans search_products ni optimize_configuration :
    l'agent sait vérifier et calculer, mais ne connaît pas le catalogue."""
    return executer_graphe(requete, llm, avec_retrieval=False, config=config)
