"""Validation de data/catalog.json : schéma par catégorie, unicité, types, valeurs.

Usage : python -m scripts.validate_catalog
Code de sortie 0 si tout est correct, 1 sinon.
"""
import json
import sys

from src.config import CATALOG_PATH, CATEGORIE_ALIAS, CATEGORIES, NIVEAUX

COMMUNS = {"id": str, "categorie": str, "marque": str, "modele": str,
           "prix_tnd": (int, float), "stock": int, "description": str}

SCHEMA = {
    "cpu": {"socket": str, "tdp_w": int, "coeurs": int},
    "carte_mere": {"socket": str, "type_ram": str, "format": str},
    "ram": {"type_ram": str, "capacite_go": int},
    "gpu": {"tdp_w": int, "longueur_mm": int, "vram_go": int, "niveau": str},
    "stockage": {"capacite_go": int, "type_stockage": str},
    "psu": {"puissance_w": int},
    "boitier": {"formats_acceptes": list, "longueur_gpu_max_mm": int, "compact": bool},
}
FORMATS = {"ATX", "mATX", "ITX"}


def valider(produits: list[dict]) -> list[str]:
    """Renvoie la liste des erreurs trouvées (vide si le catalogue est valide)."""
    erreurs, vus = [], set()
    for i, p in enumerate(produits):
        pid = p.get("id", f"#{i}")
        if pid in vus:
            erreurs.append(f"{pid} : identifiant en double")
        vus.add(pid)
        cat = CATEGORIE_ALIAS.get(p.get("categorie"))
        if cat is None:
            erreurs.append(f"{pid} : catégorie inconnue {p.get('categorie')!r}")
            continue
        for champ, typ in {**COMMUNS, **SCHEMA[cat]}.items():
            if champ not in p:
                erreurs.append(f"{pid} : champ manquant '{champ}'")
            # bool est un sous-type de int : on l'exclut explicitement
            elif not isinstance(p[champ], typ) or (typ is int and isinstance(p[champ], bool)):
                erreurs.append(f"{pid} : '{champ}' devrait être de type {typ}, reçu {type(p[champ]).__name__}")
        if isinstance(p.get("prix_tnd"), (int, float)) and p["prix_tnd"] <= 0:
            erreurs.append(f"{pid} : prix_tnd doit être > 0")
        if isinstance(p.get("stock"), int) and p["stock"] < 0:
            erreurs.append(f"{pid} : stock doit être >= 0")
        if cat == "gpu" and p.get("niveau") not in NIVEAUX:
            erreurs.append(f"{pid} : niveau inconnu {p.get('niveau')!r}")
        if cat == "carte_mere" and p.get("format") not in FORMATS:
            erreurs.append(f"{pid} : format inconnu {p.get('format')!r}")
        if cat == "boitier" and not set(p.get("formats_acceptes", [])) <= FORMATS:
            erreurs.append(f"{pid} : formats_acceptes invalides")
    presentes = {CATEGORIE_ALIAS.get(p.get("categorie")) for p in produits}
    for cat in CATEGORIES:
        if cat not in presentes:
            erreurs.append(f"Catégorie absente du catalogue : {cat}")
    return erreurs


def main() -> int:
    with open(CATALOG_PATH, encoding="utf-8") as f:
        produits = json.load(f)
    erreurs = valider(produits)
    ruptures = [p["id"] for p in produits if p.get("stock") == 0]
    print(f"{len(produits)} produits, {len(ruptures)} en rupture : {ruptures}")
    if erreurs:
        print("ÉCHEC :", *erreurs, sep="\n  - ")
        return 1
    print("Catalogue valide.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
