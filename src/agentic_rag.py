"""Agentic RAG : graphe LangGraph explicite avec boucle de correction.

    START -> planifier -> agent <-> outils
                           |
                           v (proposer_configuration)
                        verifier --(violations, iteration < MAX_ITER)--> agent
                           |
                           v (valide | refus | MAX_ITER atteint)
                        repondre -> END

- planifier : le LLM extrait les besoins vérifiables de la demande.
- agent     : le LLM choisit ; il appelle search_products (recherche), check_compatibility,
              calculate_total, optimize_configuration, puis proposer_configuration.
- outils    : exécution des appels d'outils (code Python, données du JSON).
- verifier  : vérification par le CODE (src/rules.py) ; compte les itérations.
- repondre  : le LLM rédige la réponse finale ; seule une configuration qui a passé
              le vérificateur peut être annoncée comme valide.

Le même graphe sert à l'« AI Agent » (avec_retrieval=False) : seuls les outils changent.
"""
import json
import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from src.catalog import get_produit
from src.config import MAX_ITER, RAM_MIN_GO_DEFAUT, STOCKAGE_MIN_GO_DEFAUT
from src.prompts import (AJOUT_AGENT, CONSIGNE_BASE, CONSIGNE_REPONSE, ETAPE_RECHERCHE_RAG,
                         ETAPE_RECHERCHE_SANS_RAG, PLANIFICATION)
from src.rules import Besoins, check_rules, total_tnd
from src.schema import ReponseLLM
from src.tools import OUTILS

MAX_PAS_AGENT = 30  # garde-fou : nombre total d'appels au nœud agent


class PlanBesoins(BaseModel):
    """Besoins extraits de la demande par le LLM (nœud planifier)."""
    budget_tnd: float | None = Field(description="Budget maximal en TND, null si absent.")
    niveau_min: str | None = Field(description="'1080p', '1440p', '4K' ou null.")
    compact: bool = Field(description="true si l'utilisateur veut un boîtier compact / petit PC.")
    ram_min_go: int = Field(description=f"RAM minimale en Go (défaut {RAM_MIN_GO_DEFAUT}).")
    stockage_min_go: int = Field(description=f"Stockage minimal en Go (défaut {STOCKAGE_MIN_GO_DEFAUT}).")
    coeurs_min: int | None = Field(description="Nombre minimal de cœurs CPU, null si non précisé.")
    categories_a_rechercher: list[str] = Field(description="Requêtes de recherche courtes, une par catégorie.")


class EtatAgent(TypedDict):
    requete: str
    besoins: dict
    messages: Annotated[list, add_messages]
    iteration: int                 # nombre de passages dans le vérificateur
    nb_pas: int                    # nombre d'appels au nœud agent
    proposition: list[str]
    justification_agent: str
    violations: list[dict]
    statut: str                    # en_cours | valide | refus_agent | max_iter | max_pas
    reponse: dict
    trace: Annotated[list, operator.add]


def construire_graphe(llm, avec_retrieval: bool = True):
    """Construit et compile le StateGraph. avec_retrieval=False -> variante « AI Agent »."""
    noms = (["search_products", "check_compatibility", "calculate_total", "optimize_configuration"]
            if avec_retrieval else ["check_compatibility", "calculate_total"])
    outils = [OUTILS[n] for n in noms] + [OUTILS["proposer_configuration"]]
    llm_outils = llm.bind_tools(outils)
    consigne = CONSIGNE_BASE + "\n\n" + AJOUT_AGENT.format(
        etape_recherche=ETAPE_RECHERCHE_RAG if avec_retrieval else ETAPE_RECHERCHE_SANS_RAG)

    # --- Nœuds ----------------------------------------------------------------
    def planifier(etat: EtatAgent) -> dict:
        plan = llm.with_structured_output(PlanBesoins).invoke(PLANIFICATION.format(requete=etat["requete"]))
        besoins = plan.model_dump(exclude={"categories_a_rechercher"})
        if besoins["niveau_min"] not in (None, "1080p", "1440p", "4K"):
            besoins["niveau_min"] = None
        msg = HumanMessage(f"{etat['requete']}\n\nBesoins extraits : {json.dumps(besoins, ensure_ascii=False)}\n"
                           f"Plan de recherche : {plan.categories_a_rechercher}")
        return {"besoins": besoins, "messages": [SystemMessage(consigne), msg],
                "trace": [{"etape": "planifier", "besoins": besoins, "plan": plan.categories_a_rechercher}]}

    def agent(etat: EtatAgent) -> dict:
        reponse = llm_outils.invoke(etat["messages"])
        appels = [{"outil": c["name"], "args": c["args"]} for c in reponse.tool_calls]
        return {"messages": [reponse], "nb_pas": etat["nb_pas"] + 1,
                "trace": [{"etape": "agent", "pas": etat["nb_pas"] + 1, "appels": appels,
                           "texte": _texte(reponse)[:500]}]}

    def outils_node(etat: EtatAgent) -> dict:
        dernier: AIMessage = etat["messages"][-1]
        msgs, trace = [], []
        for c in dernier.tool_calls:
            if c["name"] in noms:
                try:
                    res = OUTILS[c["name"]].invoke(c["args"])
                except Exception as e:  # argument mal formé : on le signale au LLM
                    res = json.dumps({"erreur": f"{type(e).__name__}: {e}"}, ensure_ascii=False)
            else:
                res = json.dumps({"erreur": f"outil inconnu ou non autorisé : {c['name']}"}, ensure_ascii=False)
            msgs.append(ToolMessage(content=res, tool_call_id=c["id"]))
            trace.append({"etape": "outil", "outil": c["name"], "args": c["args"], "resultat": _tronquer(res)})
        return {"messages": msgs, "trace": trace}

    def verifier(etat: EtatAgent) -> dict:
        """Vérification déterministe par le code : c'est elle qui décide, pas le LLM."""
        dernier: AIMessage = etat["messages"][-1]
        iteration = etat["iteration"] + 1
        msgs, proposition, justification = [], None, ""
        # Tout appel d'outil doit recevoir une réponse (exigence des API de tool calling).
        for c in dernier.tool_calls:
            if c["name"] == "proposer_configuration" and proposition is None:
                proposition = list(c["args"].get("ids") or [])
                justification = c["args"].get("justification", "")
                appel_id = c["id"]
            else:
                msgs.append(ToolMessage(content=json.dumps({"erreur": "appel ignoré : soumission en cours"}, ensure_ascii=False),
                                        tool_call_id=c["id"]))
        besoins = Besoins(**etat["besoins"])

        if proposition is None:  # l'agent a répondu sans soumettre
            violations = [{"code": "AUCUNE_PROPOSITION",
                           "message": "Aucune configuration soumise : appelle proposer_configuration."}]
            msgs.append(HumanMessage(violations[0]["message"]))
            statut = "max_iter" if iteration >= MAX_ITER else "en_cours"
        elif not proposition:    # refus explicite de l'agent
            violations, statut = [], "refus_agent"
            msgs.append(ToolMessage(content="Refus enregistré.", tool_call_id=appel_id))
        else:
            violations = [v.to_dict() for v in check_rules(proposition, besoins)]
            if not violations:
                statut = "valide"
                retour = f"VALIDE : total {total_tnd(proposition):.0f} TND."
            else:
                statut = "max_iter" if iteration >= MAX_ITER else "en_cours"
                retour = json.dumps({"valide": False, "iteration": iteration, "max_iterations": MAX_ITER,
                                     "violations": violations,
                                     "consigne": "Corrige la configuration puis soumets-la de nouveau."},
                                    ensure_ascii=False)
            msgs.append(ToolMessage(content=retour, tool_call_id=appel_id))
        return {"messages": msgs, "iteration": iteration, "proposition": proposition or [],
                "justification_agent": justification, "violations": violations, "statut": statut,
                "trace": [{"etape": "verifier", "iteration": iteration, "proposition": proposition,
                           "violations": violations, "statut": statut}]}

    def repondre(etat: EtatAgent) -> dict:
        statut = etat["statut"] if etat["statut"] != "en_cours" else "max_pas"
        if statut == "valide":
            ids = etat["proposition"]
            lignes = [f"- {i} : {get_produit(i)['modele']}, {get_produit(i)['prix_tnd']} TND" for i in ids]
            resume = (f"Vérification automatique RÉUSSIE pour la configuration :\n" + "\n".join(lignes) +
                      f"\nTotal calculé : {total_tnd(ids):.0f} TND.\nJustification de l'agent : "
                      f"{etat['justification_agent']}")
        else:
            raisons = {"refus_agent": "L'agent a conclu qu'aucune configuration valide n'existe.",
                       "max_iter": f"Aucune configuration valide après {MAX_ITER} itérations de correction.",
                       "max_pas": "Nombre maximal d'étapes atteint sans configuration valide."}
            resume = (f"{raisons[statut]}\nDernières violations : "
                      f"{json.dumps(etat['violations'], ensure_ascii=False)}\n"
                      f"Justification de l'agent : {etat['justification_agent']}\n"
                      "Tu dois REFUSER (ids vides) et nommer la contrainte bloquante.")
        messages = [SystemMessage(CONSIGNE_BASE), HumanMessage(etat["requete"]),
                    HumanMessage(f"{resume}\n\n{CONSIGNE_REPONSE}")]
        r = llm.with_structured_output(ReponseLLM).invoke(messages)
        # Garde-fou du graphe : seule une configuration vérifiée peut sortir comme valide.
        ecart = None
        if statut == "valide":
            if r.ids != etat["proposition"]:
                ecart = {"ids_llm": r.ids, "ids_verifies": etat["proposition"]}
            r.ids, r.configuration_valide_annoncee = etat["proposition"], True
        else:
            if r.ids or r.configuration_valide_annoncee:
                ecart = {"ids_llm": r.ids, "valide_llm": r.configuration_valide_annoncee}
            r.ids, r.configuration_valide_annoncee = [], False
        return {"statut": statut, "reponse": r.model_dump(),
                "trace": [{"etape": "repondre", "statut": statut, "correction_garde_fou": ecart}]}

    # --- Arêtes conditionnelles ---------------------------------------------------
    def apres_agent(etat: EtatAgent) -> str:
        dernier = etat["messages"][-1]
        if any(c["name"] == "proposer_configuration" for c in dernier.tool_calls) or not dernier.tool_calls:
            return "verifier"
        if etat["nb_pas"] >= MAX_PAS_AGENT:
            return "repondre"
        return "outils"

    def apres_verifier(etat: EtatAgent) -> str:
        if etat["statut"] == "en_cours" and etat["nb_pas"] < MAX_PAS_AGENT:
            return "agent"      # boucle de correction
        return "repondre"

    g = StateGraph(EtatAgent)
    g.add_node("planifier", planifier)
    g.add_node("agent", agent)
    g.add_node("outils", outils_node)
    g.add_node("verifier", verifier)
    g.add_node("repondre", repondre)
    g.add_edge(START, "planifier")
    g.add_edge("planifier", "agent")
    g.add_conditional_edges("agent", apres_agent, ["outils", "verifier", "repondre"])
    g.add_edge("outils", "agent")
    g.add_conditional_edges("verifier", apres_verifier, ["agent", "repondre"])
    g.add_edge("repondre", END)
    return g.compile()


def _texte(msg) -> str:
    c = msg.content
    if isinstance(c, list):  # certains fournisseurs renvoient des blocs
        return " ".join(b.get("text", "") for b in c if isinstance(b, dict))
    return c or ""


def _tronquer(s: str, n: int = 1500) -> str:
    return s if len(s) <= n else s[:n] + "…"


def executer_graphe(requete: str, llm, avec_retrieval: bool = True, config: dict | None = None):
    """Exécute le graphe ; renvoie (ReponseLLM, trace)."""
    graphe = construire_graphe(llm, avec_retrieval)
    etat_initial = {"requete": requete, "besoins": {}, "messages": [], "iteration": 0, "nb_pas": 0,
                    "proposition": [], "justification_agent": "", "violations": [], "statut": "en_cours",
                    "reponse": {}, "trace": []}
    # recursion_limit : chaque passage dans un nœud compte pour 1 pas LangGraph.
    cfg = {"recursion_limit": 4 * MAX_PAS_AGENT + 20, **(config or {})}
    final = graphe.invoke(etat_initial, config=cfg)
    return ReponseLLM(**final["reponse"]), final["trace"]


def agentic_rag(requete: str, llm, config: dict | None = None):
    return executer_graphe(requete, llm, avec_retrieval=True, config=config)
