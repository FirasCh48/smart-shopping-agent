"""Naive RAG : k fiches FAISS par catégorie -> prompt augmenté -> UN appel LLM. Aucune vérification.

Retrieval : 7 recherches (une par catégorie, filtre sur les métadonnées de l'index),
k = TOP_K_NAIVE_PAR_CATEGORIE fiches chacune, pour que chaque catégorie soit représentée.
Gain attendu sur le LLM seul : produits réels et prix exacts (relus dans le JSON).
Limite attendue : rien ne vérifie la compatibilité, le stock ni le total.
"""
from langchain_core.messages import HumanMessage, SystemMessage

from src.catalog import get_produit
from src.config import CATEGORIES, TOP_K_NAIVE_PAR_CATEGORIE
from src.index import rechercher, texte_fiche
from src.prompts import AJOUT_NAIVE_RAG, CONSIGNE_BASE, CONSIGNE_REPONSE
from src.schema import ReponseLLM


def construire_contexte(requete: str, k: int = TOP_K_NAIVE_PAR_CATEGORIE) -> tuple[str, list[str]]:
    """Récupère les k fiches les plus proches DANS CHAQUE catégorie et ajoute prix/stock depuis le JSON."""
    ids = [pid for cat in CATEGORIES for pid, _ in rechercher(requete, k=k, categorie=cat)]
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
    return reponse, [{"etape": "retrieval", "k_par_categorie": TOP_K_NAIVE_PAR_CATEGORIE, "k": len(ids),
                      "ids_recuperes": ids}]
