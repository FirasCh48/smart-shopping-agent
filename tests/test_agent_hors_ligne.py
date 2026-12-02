"""Tests du graphe agentique SANS API : un faux modèle de chat rejoue des réponses scriptées.

On vérifie la mécanique (boucle de correction, compteur d'itérations, garde-fou final),
pas la qualité du LLM.
"""
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from src.agentic_rag import executer_graphe
from src.config import MAX_ITER
from src.llm import CompteurLLM

VALIDE_S04 = ["CPU-001", "MB-001", "RAM-001", "GPU-003", "SSD-001", "PSU-001", "CASE-002"]
INVALIDE = ["CPU-004", "MB-001", "RAM-001", "GPU-003", "SSD-001", "PSU-001", "CASE-002"]  # R1


class FauxLLM(FakeMessagesListChatModel):
    """Faux modèle compatible bind_tools / with_structured_output (réponses dans l'ordre)."""
    def bind_tools(self, tools, **kwargs):
        return self


def appel(nom, args, i=0):
    return AIMessage(content="", tool_calls=[{"name": nom, "args": args, "id": f"c{i}"}])


PLAN = appel("PlanBesoins", {"budget_tnd": 2800, "niveau_min": "1440p", "compact": True, "ram_min_go": 16,
                             "stockage_min_go": 500, "coeurs_min": None, "categories_a_rechercher": ["gpu 1440p"]})


def reponse_finale(ids, valide):
    return appel("ReponseLLM", {"ids": ids, "total_annonce_tnd": 2420 if ids else None,
                                "configuration_valide_annoncee": valide, "justification": "test",
                                "sources_ids": ids}, 99)


def test_boucle_de_correction_puis_validation():
    llm = FauxLLM(responses=[
        PLAN,
        appel("check_compatibility", {"configuration": INVALIDE}, 1),
        appel("proposer_configuration", {"ids": INVALIDE, "justification": "essai"}, 2),
        appel("proposer_configuration", {"ids": VALIDE_S04, "justification": "corrigé"}, 3),
        reponse_finale(VALIDE_S04, True),
    ])
    compteur = CompteurLLM()
    rep, trace = executer_graphe("PC 1440p compact, budget 2800 TND", llm, config={"callbacks": [compteur]})
    verifs = [e for e in trace if e["etape"] == "verifier"]
    assert [v["statut"] for v in verifs] == ["en_cours", "valide"]
    assert verifs[0]["violations"][0]["code"] == "R1_SOCKET"
    assert rep.ids == VALIDE_S04 and rep.configuration_valide_annoncee
    assert any(e["etape"] == "outil" and e["outil"] == "check_compatibility" for e in trace)
    assert compteur.appels == 5


def test_arret_apres_max_iter_et_garde_fou():
    # L'agent soumet MAX_ITER fois une config invalide ; le LLM final prétend (à tort) qu'elle est valide.
    llm = FauxLLM(responses=[PLAN] + [appel("proposer_configuration", {"ids": INVALIDE, "justification": "x"}, i)
                                      for i in range(MAX_ITER)] + [reponse_finale(INVALIDE, True)])
    rep, trace = executer_graphe("PC 1440p compact, budget 2800 TND", llm)
    verifs = [e for e in trace if e["etape"] == "verifier"]
    assert len(verifs) == MAX_ITER and verifs[-1]["statut"] == "max_iter"
    assert rep.ids == [] and rep.configuration_valide_annoncee is False   # garde-fou du graphe
    assert trace[-1]["correction_garde_fou"] is not None


def test_refus_explicite_de_l_agent():
    llm = FauxLLM(responses=[PLAN, appel("proposer_configuration", {"ids": [], "justification": "budget trop bas"}),
                             reponse_finale([], False)])
    rep, trace = executer_graphe("PC 1440p, budget 500 TND", llm)
    assert trace[-1]["statut"] == "refus_agent" and rep.ids == []


def test_outil_non_autorise_pour_ai_agent():
    # L'AI Agent n'a pas search_products : l'appel est refusé proprement.
    llm = FauxLLM(responses=[PLAN, appel("search_products", {"query": "gpu"}, 1),
                             appel("proposer_configuration", {"ids": VALIDE_S04, "justification": "ok"}, 2),
                             reponse_finale(VALIDE_S04, True)])
    rep, trace = executer_graphe("PC 1440p compact, budget 2800 TND", llm, avec_retrieval=False)
    outil = next(e for e in trace if e["etape"] == "outil")
    assert "non autorisé" in outil["resultat"]
    assert rep.configuration_valide_annoncee
