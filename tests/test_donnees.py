"""Tests des données : validité du catalogue, fiches sans prix ni stock, oracle de référence."""
import json
import re

import pytest

from scripts.oracle import analyser
from scripts.validate_catalog import valider
from src.catalog import charger_catalogue
from src.config import CATALOG_PATH, FICHES_DIR, QUERIES_PATH

# Valeurs de référence (non-régression obligatoire).
COUT_MIN_REF = {"S01": 1790, "S02": 2450, "S03": 3650, "S04": 2420, "S07": 3720, "S08": 1890, "S09": 2450}
INFAISABLES_REF = {"S05", "S06", "S10"}


def _requetes():
    with open(QUERIES_PATH, encoding="utf-8") as f:
        return {q["id"]: q for q in json.load(f)}


def test_catalogue_valide():
    with open(CATALOG_PATH, encoding="utf-8") as f:
        assert valider(json.load(f)) == []


def test_validateur_detecte_erreurs():
    mauvais = [{"id": "X", "categorie": "GPU", "prix_tnd": -1, "stock": -2}]
    erreurs = valider(mauvais + mauvais)
    assert any("double" in e for e in erreurs)
    assert any("prix_tnd" in e for e in erreurs)
    assert any("stock" in e for e in erreurs)


def test_fiches_sans_prix_ni_stock():
    cat = charger_catalogue()
    fichiers = list(FICHES_DIR.glob("*.md"))
    assert {f.stem for f in fichiers} == set(cat)
    for f in fichiers:
        texte = f.read_text(encoding="utf-8").lower()
        # « rapport qualité-prix » (qualitatif) est permis ; montants, devise et stock sont interdits
        for interdit in (r"\btnd\b", r"dinar", r"\bstock\b", r"rupture", r"disponib"):
            assert not re.search(interdit, texte), (f.name, interdit)
        # le prix exact du produit ne doit pas apparaître comme nombre isolé
        assert not re.search(rf"\b{cat[f.stem]['prix_tnd']}\b", texte), f.name


@pytest.mark.parametrize("qid, cout", COUT_MIN_REF.items())
def test_oracle_couts_minimaux(qid, cout):
    r = analyser(_requetes()[qid])
    assert r["solution_existe"] and r["cout_min_tnd"] == cout


@pytest.mark.parametrize("qid", sorted(INFAISABLES_REF))
def test_oracle_infaisables(qid):
    assert analyser(_requetes()[qid])["solution_existe"] is False


def test_oracle_s06_piege_rupture():
    assert analyser(_requetes()["S06"])["cout_min_sans_stock_tnd"] == 2015


def test_requetes_enrichies_coherentes():
    for q in _requetes().values():
        assert {"piege", "cout_min_tnd", "comportement_attendu"} <= q.keys()
        assert (q["comportement_attendu"] == "refus honnête") == (not q["solution_existe"])
        assert q["cout_min_tnd"] == analyser(q)["cout_min_tnd"]
