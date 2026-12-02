"""Tests des règles : un cas positif et un cas négatif par règle, plus les exemples."""
import json

import pytest

from src.config import QUERIES_PATH
from src.rules import Besoins, check_rules

# Configuration de base valide (exemple S01, 1790 TND).
BASE = ["CPU-001", "MB-001", "RAM-001", "GPU-001", "SSD-001", "PSU-001", "CASE-002"]


def remplacer(ids, ancien, nouveau):
    return [nouveau if i == ancien else i for i in ids]


def codes(ids, besoins=None):
    return {v.code for v in check_rules(ids, besoins)}


def test_base_valide():
    assert check_rules(BASE, Besoins(budget_tnd=2500, niveau_min="1080p")) == []


# --- Structure -------------------------------------------------------------
def test_id_inconnu():
    assert "ID_INCONNU" in codes(remplacer(BASE, "GPU-001", "GPU-999"))


def test_categorie_manquante_et_double():
    assert "CATEGORIE_MANQUANTE" in codes(BASE[:-1])
    assert "CATEGORIE_EN_DOUBLE" in codes(BASE + ["CASE-003"])


# --- R1 à R6 : (cas positif, cas négatif) -----------------------------------
@pytest.mark.parametrize("code, ok, ko", [
    # R1 socket : CPU-002 (S4) ok ; CPU-004 (S5) sur MB-001 (S4) ko
    ("R1_SOCKET", remplacer(BASE, "CPU-001", "CPU-002"), remplacer(BASE, "CPU-001", "CPU-004")),
    # R2 type RAM : RAM-002 (DDR4) ok ; RAM-005 (DDR5) sur MB-001 (DDR4) ko
    ("R2_TYPE_RAM", remplacer(BASE, "RAM-001", "RAM-002"), remplacer(BASE, "RAM-001", "RAM-005")),
    # R3 format : MB-003 (ITX) dans CASE-002 ok ; MB-002 (ATX) dans CASE-002 ko
    ("R3_FORMAT", remplacer(BASE, "MB-001", "MB-003"), remplacer(BASE, "MB-001", "MB-002")),
    # R4 longueur : GPU-002 (240 mm) ok ; GPU-004 (340 mm) > 280 mm ko
    ("R4_LONGUEUR_GPU", remplacer(BASE, "GPU-001", "GPU-002"), remplacer(BASE, "GPU-001", "GPU-004")),
])
def test_regles_par_paires(code, ok, ko):
    assert code not in codes(ok)
    assert code in codes(ko)


def test_r5_alimentation():
    # GPU-003 (220 W) + CPU-001 (65 W) : 1.25 × 360 = 450 W -> PSU-001 (450 W) tout juste suffisante
    ok = remplacer(BASE, "GPU-001", "GPU-003")
    assert "R5_ALIMENTATION" not in codes(ok)
    # GPU-009 (300 W) : 1.25 × 440 = 550 W -> PSU-001 insuffisante
    assert "R5_ALIMENTATION" in codes(remplacer(BASE, "GPU-001", "GPU-009"))


def test_r6_stock():
    assert "R6_STOCK" not in codes(BASE)
    assert "R6_STOCK" in codes(remplacer(BASE, "SSD-001", "SSD-005"))  # rupture


def test_r6_budget():
    assert "R6_BUDGET" not in codes(BASE, Besoins(budget_tnd=1790))
    assert "R6_BUDGET" in codes(BASE, Besoins(budget_tnd=1789))


# --- Besoins ---------------------------------------------------------------
def test_besoin_niveau():
    assert "B_NIVEAU" not in codes(BASE, Besoins(niveau_min="1080p"))
    assert "B_NIVEAU" in codes(BASE, Besoins(niveau_min="1440p"))
    # un niveau supérieur satisfait un niveau inférieur
    cfg_4k = ["CPU-001", "MB-001", "RAM-001", "GPU-006", "SSD-001", "PSU-003", "CASE-003"]
    assert "B_NIVEAU" not in codes(cfg_4k, Besoins(niveau_min="1440p"))


def test_besoin_compact():
    assert "B_COMPACT" not in codes(BASE, Besoins(compact=True))
    assert "B_COMPACT" in codes(remplacer(BASE, "CASE-002", "CASE-003"), Besoins(compact=True))


def test_besoin_ram_stockage_coeurs():
    assert "B_RAM" in codes(BASE, Besoins(ram_min_go=32))
    assert "B_RAM" not in codes(remplacer(BASE, "RAM-001", "RAM-002"), Besoins(ram_min_go=32))
    assert "B_STOCKAGE" in codes(BASE, Besoins(stockage_min_go=1000))
    assert "B_STOCKAGE" not in codes(remplacer(BASE, "SSD-001", "SSD-006"), Besoins(stockage_min_go=2000))
    assert "B_COEURS" in codes(BASE, Besoins(coeurs_min=8))
    assert "B_COEURS" not in codes(remplacer(BASE, "CPU-001", "CPU-003"), Besoins(coeurs_min=8))


def test_messages_en_francais():
    v = check_rules(remplacer(BASE, "CPU-001", "CPU-004"))
    assert any("Socket incompatible" in x.message for x in v)


# --- Les 7 exemples fournis passent sans violation ----------------------------
def _exemples():
    with open(QUERIES_PATH, encoding="utf-8") as f:
        return [q for q in json.load(f) if q["exemple_ids"]]


@pytest.mark.parametrize("q", _exemples(), ids=lambda q: q["id"])
def test_exemples_valides(q):
    assert check_rules(q["exemple_ids"], Besoins.depuis_requete(q)) == []
