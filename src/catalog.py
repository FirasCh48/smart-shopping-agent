"""Accès au catalogue : seule source de vérité (prix, stock, attributs)."""
import json
from functools import lru_cache

from src.config import CATALOG_PATH, CATEGORIE_ALIAS, CATEGORIES


def normaliser_categorie(cat: str) -> str:
    """Renvoie la catégorie canonique (ex. 'CPU' -> 'cpu')."""
    if cat not in CATEGORIE_ALIAS:
        raise ValueError(f"Catégorie inconnue : {cat!r}")
    return CATEGORIE_ALIAS[cat]


@lru_cache(maxsize=1)
def charger_catalogue() -> dict[str, dict]:
    """Charge catalog.json et renvoie {id: produit}, avec un champ 'cat' canonique ajouté."""
    with open(CATALOG_PATH, encoding="utf-8") as f:
        produits = json.load(f)
    catalogue = {}
    for p in produits:
        p = dict(p)
        p["cat"] = normaliser_categorie(p["categorie"])
        catalogue[p["id"]] = p
    return catalogue


def get_produit(pid: str) -> dict | None:
    """Produit par identifiant, ou None s'il n'existe pas."""
    return charger_catalogue().get(pid)


def produits_par_categorie(cat: str, en_stock_seulement: bool = False) -> list[dict]:
    """Liste des produits d'une catégorie (canonique ou alias), triés par prix croissant."""
    cat = normaliser_categorie(cat)
    res = [p for p in charger_catalogue().values() if p["cat"] == cat]
    if en_stock_seulement:
        res = [p for p in res if p["stock"] > 0]
    return sorted(res, key=lambda p: p["prix_tnd"])


def resume_produit(p: dict) -> dict:
    """Vue compacte d'un produit (pour les outils et l'interface) : données du JSON uniquement."""
    exclus = {"description", "marque", "categorie"}
    return {k: v for k, v in p.items() if k not in exclus}


__all__ = ["CATEGORIES", "charger_catalogue", "get_produit", "produits_par_categorie",
           "normaliser_categorie", "resume_produit"]
