"""Tests des outils (sans LLM). search_products utilise l'index FAISS local."""
import json

from src.tools import OUTILS, calculate_total, check_compatibility, optimize_configuration, search_products

VALIDE = ["CPU-001", "MB-001", "RAM-001", "GPU-003", "SSD-001", "PSU-001", "CASE-002"]


def test_check_compatibility():
    assert json.loads(check_compatibility(VALIDE))["valide"] is True
    r = json.loads(check_compatibility(["GPU-008" if i == "GPU-003" else i for i in VALIDE]))
    assert not r["valide"] and r["violations"][0]["code"] == "R6_STOCK"


def test_calculate_total():
    r = json.loads(calculate_total(VALIDE, 2400))
    assert r["total_tnd"] == 2420 and r["ecart_tnd"] == -20 and r["dans_le_budget"] is False
    assert json.loads(calculate_total(["XXX-1"]))["ids_inconnus"] == ["XXX-1"]


def test_optimize_configuration():
    cher = ["CPU-001", "MB-001", "RAM-001", "GPU-003", "SSD-002", "PSU-001", "CASE-005"]
    r = json.loads(optimize_configuration(cher, 2500))
    # pièce la plus chère remplaçable : CASE-005 (230) -> CASE-002 (190), compact conservé
    assert r["remplacer"] == "CASE-005" and r["par"] == "CASE-002" and r["economie_tnd"] == 40


def test_outils_langchain_ont_un_schema():
    schema = OUTILS["search_products"].args
    assert {"query", "categorie", "prix_max"} <= schema.keys()
    assert "Recherche des produits" in OUTILS["search_products"].description


def test_search_products_exclut_les_ruptures_et_filtre():
    r = json.loads(search_products("carte graphique 1440p courte pour boîtier compact", categorie="gpu"))
    ids = [p["id"] for p in r]
    assert "GPU-008" not in ids                      # rupture exclue par défaut
    assert all(p["cat"] == "gpu" for p in r)
    assert "GPU-003" in ids
    avec = json.loads(search_products("carte graphique 1440p courte pour boîtier compact", categorie="GPU",
                                      inclure_rupture=True))
    assert "GPU-008" in [p["id"] for p in avec]      # le piège est bien proche sémantiquement
    bon_marche = json.loads(search_products("carte graphique", categorie="gpu", prix_max=900))
    assert all(p["prix_tnd"] <= 900 for p in bon_marche)
