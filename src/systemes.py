"""Point d'entrée commun : exécute un des 4 systèmes et mesure latence, appels et tokens."""
import json
import time
from datetime import datetime

from src.agentic_rag import agentic_rag
from src.baselines import ai_agent, llm_seul
from src.config import TRACES_DIR
from src.llm import CompteurLLM, creer_llm
from src.naive_rag import naive_rag
from src.schema import SortieSysteme

SYSTEMES = {
    "llm_seul": llm_seul,
    "naive_rag": naive_rag,
    "ai_agent": ai_agent,
    "agentic_rag": agentic_rag,
}
LIBELLES = {"llm_seul": "LLM seul", "naive_rag": "Naive RAG", "ai_agent": "AI Agent",
            "agentic_rag": "Agentic RAG"}


def executer(systeme: str, requete: str, llm=None, sauver_trace: bool = True) -> SortieSysteme:
    """Lance `systeme` sur `requete` et renvoie la sortie commune, métriques comprises.

    Une erreur technique (API, quota, parsing) n'interrompt pas l'évaluation : elle est
    consignée dans `erreur` et la réponse est vide.
    """
    llm = llm or creer_llm()
    compteur = CompteurLLM()
    config = {"callbacks": [compteur]}
    debut = time.perf_counter()
    try:
        reponse, trace = SYSTEMES[systeme](requete, llm, config=config)
        sortie = SortieSysteme(systeme=systeme, **reponse.model_dump(), trace=trace)
    except Exception as e:  # on enregistre l'échec au lieu de le masquer
        sortie = SortieSysteme(systeme=systeme, ids=[], total_annonce_tnd=None,
                               configuration_valide_annoncee=False, justification="", sources_ids=[],
                               erreur=f"{type(e).__name__}: {e}")
    sortie.latence_s = round(time.perf_counter() - debut, 3)
    sortie.nb_appels_llm, sortie.tokens = compteur.appels, compteur.tokens
    if sauver_trace and sortie.trace:
        TRACES_DIR.mkdir(exist_ok=True)
        nom = f"{datetime.now():%Y%m%d_%H%M%S}_{systeme}.json"
        (TRACES_DIR / nom).write_text(json.dumps({"requete": requete, **sortie.model_dump()},
                                                 ensure_ascii=False, indent=2), encoding="utf-8")
    return sortie
