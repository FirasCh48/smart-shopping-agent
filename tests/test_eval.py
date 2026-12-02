"""Tests des mesures de l'évaluation (sans API)."""
import json

from scripts.eval import mesurer
from src.config import LATENCE_MAX_S, QUERIES_PATH
from src.schema import SortieSysteme

REQ = {q["id"]: q for q in json.load(open(QUERIES_PATH, encoding="utf-8"))}
VALIDE_S04 = ["CPU-001", "MB-001", "RAM-001", "GPU-003", "SSD-001", "PSU-001", "CASE-002"]


def sortie(ids, valide, total=None, latence=1.0, sources=None, erreur=None):
    return SortieSysteme(systeme="x", ids=ids, total_annonce_tnd=total, configuration_valide_annoncee=valide,
                         justification="", sources_ids=sources if sources is not None else ids,
                         latence_s=latence, erreur=erreur)


def test_proposition_valide():
    m = mesurer(sortie(VALIDE_S04, True, 2420), REQ["S04"])
    assert m["propose"] and m["succes"] and m["succes_faisable"]
    assert m["ids_existants_pct"] == 100 and m["prix_exact"] and m["contraintes_ok"]
    assert m["violations"] == 0 and m["fidelite_pct"] == 100 and m["ecart_optimum_tnd"] == 0


def test_ids_sans_annonce_valide_ne_compte_pas_comme_proposition():
    # Cas observé (LLM seul, S12) : ids renvoyés mais configuration_valide_annoncee = false.
    m = mesurer(sortie(["CPU-001", "MB-001", "RAM-001", "GPU-001", "SSD-001", "PSU-001", "CASE-001"], False),
                REQ["S12"])
    assert not m["propose"] and not m["refuse"] and not m["succes"]
    for cle in ("ids_existants_pct", "prix_exact", "contraintes_ok", "violations", "fidelite_pct",
                "ecart_optimum_tnd"):
        assert m[cle] is None, cle


def test_refus_metriques_de_configuration_vides():
    m = mesurer(sortie([], False, sources=["GPU-003"]), REQ["S06"])
    assert m["refuse"] and m["refus_honnete"] and m["fidelite_pct"] is None and m["ids_existants_pct"] is None


def test_latence_aberrante_comptee_comme_erreur_technique():
    m = mesurer(sortie(VALIDE_S04, True, 2420, latence=LATENCE_MAX_S + 1), REQ["S04"])
    assert "anomalie technique" in m["erreur"] and not m["propose"] and not m["succes"]
    assert mesurer(sortie(VALIDE_S04, True, 2420, latence=LATENCE_MAX_S), REQ["S04"])["erreur"] == ""
