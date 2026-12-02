"""Tests du Naive RAG (sans API) : retrieval par catégorie et un seul appel LLM."""
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from src.catalog import get_produit
from src.config import CATEGORIES, TOP_K_NAIVE_PAR_CATEGORIE
from src.llm import CompteurLLM
from src.naive_rag import construire_contexte, naive_rag


def test_contexte_couvre_les_7_categories():
    contexte, ids = construire_contexte("PC gaming 1440p compact, budget 2800 TND")
    assert len(ids) == len(CATEGORIES) * TOP_K_NAIVE_PAR_CATEGORIE == 21
    assert len(set(ids)) == 21
    for cat in CATEGORIES:
        assert sum(get_produit(i)["cat"] == cat for i in ids) == TOP_K_NAIVE_PAR_CATEGORIE
    # prix et stock viennent du JSON, pas de l'index
    assert f"Prix : {get_produit(ids[0])['prix_tnd']} TND" in contexte


def test_un_seul_appel_llm_et_aucune_verification():
    class FauxLLM(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    # Réponse volontairement invalide (R1) : le Naive RAG la renvoie telle quelle.
    invalide = ["CPU-004", "MB-001", "RAM-001", "GPU-003", "SSD-001", "PSU-001", "CASE-002"]
    llm = FauxLLM(responses=[AIMessage(content="", tool_calls=[{"name": "ReponseLLM", "id": "x", "args": {
        "ids": invalide, "total_annonce_tnd": 1, "configuration_valide_annoncee": True,
        "justification": "t", "sources_ids": invalide}}])])
    compteur = CompteurLLM()
    rep, trace = naive_rag("PC 1440p", llm, config={"callbacks": [compteur]})
    assert compteur.appels == 1
    assert rep.ids == invalide and rep.configuration_valide_annoncee
    assert trace[0]["k"] == 21
