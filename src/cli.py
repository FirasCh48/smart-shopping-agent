"""Ligne de commande : lance un des 4 systèmes sur une requête.

Exemples :
    python -m src.cli --systeme agentic_rag "PC 1440p compact, budget 2800 TND"
    python -m src.cli --systeme tous --budget 2200 "PC 1440p"
"""
import argparse
import json
import sys

from src.llm import creer_llm
from src.rules import Besoins, check_rules
from src.systemes import LIBELLES, SYSTEMES, executer


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Smart Shopping Agent — exécution d'un système")
    ap.add_argument("requete", help="demande en français")
    ap.add_argument("--systeme", default="agentic_rag", choices=[*SYSTEMES, "tous"])
    ap.add_argument("--budget", type=float, help="budget en TND (ajouté à la requête et utilisé pour la vérification)")
    ap.add_argument("--json", action="store_true", help="affiche la sortie complète en JSON")
    args = ap.parse_args()

    requete = args.requete + (f" Budget : {args.budget:.0f} TND." if args.budget else "")
    llm = creer_llm()
    for s in (SYSTEMES if args.systeme == "tous" else [args.systeme]):
        sortie = executer(s, requete, llm)
        if args.json:
            print(json.dumps(sortie.model_dump(), ensure_ascii=False, indent=2))
            continue
        print(f"\n=== {LIBELLES[s]} ===")
        if sortie.erreur:
            print("ERREUR :", sortie.erreur)
        print("Configuration :", sortie.ids or "(refus)")
        print("Total annoncé :", sortie.total_annonce_tnd, "TND")
        print("Justification :", sortie.justification)
        # Contrôle indépendant par le code (ne dépend pas de ce que le système affirme)
        violations = check_rules(sortie.ids, Besoins(budget_tnd=args.budget)) if sortie.ids else []
        print("Violations vérifiées par le code :", [v.code for v in violations] or "aucune")
        print(f"Appels LLM : {sortie.nb_appels_llm} · tokens : {sortie.tokens} · latence : {sortie.latence_s} s")


if __name__ == "__main__":
    main()
