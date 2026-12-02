"""Naive RAG : top-k fiches FAISS -> prompt augmenté -> réponse. Aucune vérification.

Gain attendu sur le LLM seul : produits réels et prix exacts (relus dans le JSON).
Limite attendue : rien ne vérifie la compatibilité, le stock ni le total.
"""
from langchain_core.messages import HumanMessage, SystemMessage

from src.catalog import get_produit
from src.config import TOP_K_NAIVE
from src.index import rechercher, texte_fiche
from src.prompts import AJOUT_NAIVE_RAG, CONSIGNE_BASE, CONSIGNE_REPONSE
from src.schema import ReponseLLM


def construire_contexte(requete: str, k: int = TOP_K_NAIVE) -> tuple[str, list[str]]:
    """Récupère les k fiches les plus proches et ajoute prix/stock depuis le catalogue JSON."""
    ids = [pid for pid, _ in rechercher(requete, k=k)]
    blocs = []
    for pid in ids:
        p = get_produit(pid)
        blocs.append(f"{texte_fiche(pid).strip()}\nPrix : {p['prix_tnd']} TND ; stock : {p['stock']}")
    return "\n\n---\n\n".join(blocs), ids


def naive_rag(requete: str, llm, config: dict | None = None) -> tuple[ReponseLLM, list[dict]]:
    contexte, ids = construire_contexte(requete)
    messages = [SystemMessage(CONSIGNE_BASE + "\n\n" + AJOUT_NAIVE_RAG.format(contexte=contexte)),
                HumanMessage(f"{requete}\n\n{CONSIGNE_REPONSE}")]
    reponse = llm.with_structured_output(ReponseLLM).invoke(messages, config=config)
    return reponse, [{"etape": "retrieval", "k": len(ids), "ids_recuperes": ids}]
