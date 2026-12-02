"""Outils exposés au LLM (Tool Calling).

Chaque outil est une fonction Python ordinaire (testable directement) dont la
docstring sert de description au LLM. Toutes les données renvoyées (prix,
stock, attributs) sont lues dans catalog.json ; toutes les vérifications
passent par src/rules.py.
"""
import json

from langchain_core.tools import tool

from src.catalog import get_produit, normaliser_categorie, produits_par_categorie, resume_produit
from src.config import TOP_K_OUTIL
from src.index import rechercher, texte_fiche
from src.rules import check_rules, total_tnd

# Attribut qui ne doit pas se dégrader lors d'un remplacement (optimize_configuration).
ATTRIBUT_CLE = {"cpu": "coeurs", "ram": "capacite_go", "stockage": "capacite_go",
                "psu": "puissance_w", "gpu": "vram_go"}


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _extrait(pid: str) -> str:
    """Partie rédigée de la fiche (dernier paragraphe), utile au LLM pour les limites."""
    return texte_fiche(pid).strip().split("\n\n")[-1]


def search_products(query: str, categorie: str | None = None, prix_max: float | None = None,
                    inclure_rupture: bool = False) -> str:
    """Recherche des produits dans le catalogue SimuPC (recherche sémantique sur les fiches + filtres).

    Args:
        query: description en français de ce que tu cherches (ex. « carte graphique 1440p courte pour boîtier compact »).
        categorie: une des catégories cpu, carte_mere, ram, gpu, stockage, psu, boitier (recommandé).
        prix_max: prix maximal en TND (optionnel).
        inclure_rupture: false par défaut ; les produits en rupture de stock sont alors exclus.

    Returns:
        JSON : liste des meilleurs produits avec id, prix_tnd, stock, attributs techniques et extrait de fiche.
    """
    try:
        cat = normaliser_categorie(categorie) if categorie else None
    except ValueError as e:
        return _json({"erreur": str(e)})
    resultats = []
    for pid, score in rechercher(query, k=60, categorie=cat):
        p = get_produit(pid)  # le JSON fait foi pour prix et stock
        if not inclure_rupture and p["stock"] <= 0:
            continue
        if prix_max is not None and p["prix_tnd"] > prix_max:
            continue
        resultats.append({**resume_produit(p), "score": round(score, 3), "extrait": _extrait(pid)})
        if len(resultats) >= TOP_K_OUTIL:
            break
    return _json(resultats or {"resultat": "aucun produit ne correspond à ces filtres"})


def check_compatibility(configuration: list[str]) -> str:
    """Vérifie une configuration complète (7 ids) avec les règles R1 à R6 (sauf budget) et le stock.

    Args:
        configuration: liste des identifiants, une pièce par catégorie.

    Returns:
        JSON : {"valide": bool, "violations": [{code, message, ids}]} ; violations vide si tout est compatible.
    """
    v = check_rules(configuration)
    return _json({"valide": not v, "violations": [x.to_dict() for x in v]})


def calculate_total(configuration: list[str], budget: float | None = None) -> str:
    """Calcule le prix total d'une configuration à partir du catalogue.

    Args:
        configuration: liste des identifiants.
        budget: budget en TND (optionnel), pour calculer l'écart.

    Returns:
        JSON : total en TND, détail des prix, écart au budget (positif = marge restante), ids inconnus.
    """
    detail = {i: get_produit(i)["prix_tnd"] for i in configuration if get_produit(i)}
    inconnus = [i for i in configuration if not get_produit(i)]
    total = total_tnd(configuration)
    res = {"total_tnd": total, "detail": detail, "ids_inconnus": inconnus}
    if budget is not None:
        res.update(budget_tnd=budget, ecart_tnd=budget - total, dans_le_budget=total <= budget)
    return _json(res)


def optimize_configuration(configuration: list[str], budget: float) -> str:
    """Propose de remplacer la pièce la plus coûteuse qui peut l'être par une alternative moins chère.

    En partant de la pièce la plus chère, cherche dans la même catégorie l'alternative en stock la moins
    chère qui garde la configuration compatible (R1 à R5) sans dégrader l'attribut clé de la pièce
    (cœurs, capacité, puissance, VRAM, niveau GPU, compacité du boîtier).

    Args:
        configuration: liste des 7 identifiants actuels.
        budget: budget en TND.

    Returns:
        JSON : remplacement proposé (ancien id, nouvel id, économie, nouveau total) ou message si rien n'est possible.
    """
    pieces = sorted((p for p in map(get_produit, configuration) if p), key=lambda p: -p["prix_tnd"])
    total = total_tnd(configuration)
    for p in pieces:
        for alt in produits_par_categorie(p["cat"], en_stock_seulement=True):
            if alt["prix_tnd"] >= p["prix_tnd"]:
                break  # liste triée par prix croissant
            cle = ATTRIBUT_CLE.get(p["cat"])
            if cle and alt[cle] < p[cle]:
                continue
            if p["cat"] == "gpu" and alt["niveau"] != p["niveau"]:
                continue
            if p["cat"] == "boitier" and p.get("compact") and not alt.get("compact"):
                continue
            nouvelle = [alt["id"] if i == p["id"] else i for i in configuration]
            if not check_rules(nouvelle):
                nt = total - p["prix_tnd"] + alt["prix_tnd"]
                return _json({"remplacer": p["id"], "par": alt["id"], "economie_tnd": p["prix_tnd"] - alt["prix_tnd"],
                              "nouveau_total_tnd": nt, "dans_le_budget": nt <= budget,
                              "nouvelle_configuration": nouvelle})
    return _json({"resultat": "aucun remplacement unitaire moins cher et compatible", "total_tnd": total,
                  "dans_le_budget": total <= budget})


def proposer_configuration(ids: list[str], justification: str) -> str:
    """Soumet ta configuration finale (7 ids) pour vérification automatique, ou une liste vide pour refuser.

    Args:
        ids: les 7 identifiants retenus, ou [] si aucune configuration valide n'existe.
        justification: explication courte en français ; en cas de refus, nommer la contrainte bloquante.
    """
    return "Configuration reçue : vérification automatique en cours."


# Objets Tool LangChain (description = docstring, schéma = signature).
OUTILS = {f.__name__: tool(f, parse_docstring=True) for f in
          (search_products, check_compatibility, calculate_total, optimize_configuration, proposer_configuration)}
