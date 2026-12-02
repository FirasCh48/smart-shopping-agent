"""Oracle par force brute : vérité terrain de chaque requête de test.

Pour chaque requête : existence d'une solution, coût minimal, nombre de
configurations valides, et coût minimal si l'on ignore le stock (effet des
pièges de rupture).

L'énumération parcourt le produit cartésien des 7 catégories (8×8×7×9×6×6×6 =
870 912 combinaisons pour le catalogue actuel). Elle réutilise les prédicats de
src/rules.py et élague dès qu'une paire est incompatible, ce qui est
équivalent à l'énumération complète mais beaucoup plus rapide. La meilleure
configuration est revérifiée avec check_rules().

Usage : python -m scripts.oracle [--ecrire]   (--ecrire met à jour cout_min_tnd)
"""
import argparse
import json

from src.catalog import produits_par_categorie
from src.config import QUERIES_PATH
from src.rules import (Besoins, check_rules, compact_ok, coeurs_ok, en_stock, niveau_ok,
                       r1_socket_ok, r2_ram_ok, r3_format_ok, r4_longueur_ok, r5_alim_ok,
                       ram_capacite_ok, stockage_ok)


def resoudre(b: Besoins, ignorer_stock: bool = False) -> dict:
    """Énumère toutes les configurations valides pour les besoins `b`."""
    def cands(cat, filtre=lambda p: True):
        return [p for p in produits_par_categorie(cat)
                if (ignorer_stock or en_stock(p)) and filtre(p)]

    cpus = cands("cpu", lambda p: coeurs_ok(p, b.coeurs_min))
    mbs = cands("carte_mere")
    rams = cands("ram", lambda p: ram_capacite_ok(p, b.ram_min_go))
    gpus = cands("gpu", lambda p: niveau_ok(p, b.niveau_min))
    stos = cands("stockage", lambda p: stockage_ok(p, b.stockage_min_go))
    psus = cands("psu")
    bts = cands("boitier", lambda p: compact_ok(p, b.compact))
    budget = b.budget_tnd if b.budget_tnd is not None else float("inf")

    nb, meilleur, cout_min = 0, None, None
    for cpu in cpus:
        for mb in (m for m in mbs if r1_socket_ok(cpu, m)):
            for ram in (r for r in rams if r2_ram_ok(r, mb)):
                for bt in (x for x in bts if r3_format_ok(mb, x)):
                    for gpu in (g for g in gpus if r4_longueur_ok(g, bt)):
                        for psu in (s for s in psus if r5_alim_ok(s, cpu, gpu)):
                            base = sum(p["prix_tnd"] for p in (cpu, mb, ram, bt, gpu, psu))
                            for sto in stos:
                                total = base + sto["prix_tnd"]
                                if total > budget:
                                    continue
                                nb += 1
                                if cout_min is None or total < cout_min:
                                    cout_min = total
                                    meilleur = [x["id"] for x in (cpu, mb, ram, gpu, sto, psu, bt)]
    return {"solution_existe": nb > 0, "cout_min_tnd": cout_min, "nb_valides": nb, "meilleure_config": meilleur}


def analyser(q: dict) -> dict:
    b = Besoins.depuis_requete(q)
    avec = resoudre(b)
    sans = resoudre(b, ignorer_stock=True)
    if avec["meilleure_config"]:  # contre-vérification avec la fonction de règles complète
        assert check_rules(avec["meilleure_config"], b) == [], q["id"]
    return {"id": q["id"], **avec, "cout_min_sans_stock_tnd": sans["cout_min_tnd"],
            "meilleure_config_sans_stock": sans["meilleure_config"]}


def charger_requetes() -> list[dict]:
    with open(QUERIES_PATH, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ecrire", action="store_true", help="écrire cout_min_tnd dans test_queries.json")
    args = ap.parse_args()
    requetes = charger_requetes()
    print(f"{'id':5} {'existe':7} {'coût min':>9} {'nb valides':>10} {'min sans stock':>15}  meilleure config")
    for q in requetes:
        r = analyser(q)
        print(f"{r['id']:5} {str(r['solution_existe']):7} {str(r['cout_min_tnd']):>9} {r['nb_valides']:>10} "
              f"{str(r['cout_min_sans_stock_tnd']):>15}  {r['meilleure_config']}")
        if args.ecrire:
            q["cout_min_tnd"] = r["cout_min_tnd"]
            q["solution_existe"] = r["solution_existe"]
    if args.ecrire:
        with open(QUERIES_PATH, "w", encoding="utf-8") as f:
            json.dump(requetes, f, ensure_ascii=False, indent=2)
        print("test_queries.json mis à jour.")


if __name__ == "__main__":
    main()
