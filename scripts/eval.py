"""Évaluation comparative : 4 systèmes × requêtes de test × répétitions.

Tous les critères sont calculés par le CODE (src/rules.py + catalogue), jamais par le LLM.

Cache à deux niveaux (pour relancer sans tout refacturer) :
- results/runs/<systeme>_<requete>_rep<r>.json : sortie complète d'une exécution (latence d'origine incluse) ;
- llm_cache/rep<r>.sqlite : cache des réponses du LLM (une base par répétition pour garder
  les répétitions indépendantes).

Usage :
    python -m scripts.eval                 # tout, 3 répétitions
    python -m scripts.eval --dry-run       # 2 requêtes (S04, S06), 1 répétition
    python -m scripts.eval --repetitions 1 --systemes agentic_rag naive_rag
    python -m scripts.eval --forcer        # ignore le cache d'exécutions
    python -m scripts.eval --cache-seul    # aucun appel LLM : synthèse depuis le cache
"""
import argparse
import json
import statistics as st

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.catalog import get_produit  # noqa: E402
from src.config import DEMO_CACHE_DIR, LATENCE_MAX_S, LLM_MODEL, LLM_PROVIDER, QUERIES_PATH, RESULTS_DIR  # noqa: E402
from src.llm import creer_llm  # noqa: E402
from src.rules import Besoins, check_rules, total_tnd  # noqa: E402
from src.schema import SortieSysteme  # noqa: E402
from src.systemes import LIBELLES, SYSTEMES, executer  # noqa: E402

RUNS_DIR = RESULTS_DIR / "runs"
REQUETES_DRY_RUN = ["S04", "S06"]
CODES_BESOINS = {"R6_BUDGET", "B_NIVEAU", "B_COMPACT", "B_RAM", "B_STOCKAGE", "B_COEURS"}


def mesurer(sortie: SortieSysteme, q: dict) -> dict:
    """Calcule les critères d'une exécution à partir de la sortie commune et de la vérité terrain."""
    faisable = bool(q["solution_existe"])
    ids, sources = sortie.ids, sortie.sources_ids
    erreur = sortie.erreur or ""
    if not erreur and sortie.latence_s > LATENCE_MAX_S:
        erreur = f"anomalie technique : latence {sortie.latence_s:.0f} s > {LATENCE_MAX_S} s"
    # « Propose » = renvoie des ids ET les annonce comme une configuration valide.
    # Les métriques sur configuration ne portent QUE sur ces exécutions.
    propose = bool(ids) and sortie.configuration_valide_annoncee and not erreur
    refuse = not ids and not sortie.configuration_valide_annoncee and not erreur
    existants = [i for i in ids if get_produit(i)]
    m = {
        "requete": q["id"], "faisable": faisable, "systeme": sortie.systeme,
        "erreur": erreur, "propose": propose, "refuse": refuse,
        "ids": " ".join(ids), "total_annonce_tnd": sortie.total_annonce_tnd,
        # Exactitude : ids existants et total annoncé = somme des prix catalogue
        "ids_existants_pct": 100 * len(existants) / len(ids) if propose else None,
        "prix_exact": (len(existants) == len(ids) and sortie.total_annonce_tnd is not None
                       and abs(sortie.total_annonce_tnd - total_tnd(ids)) < 0.5) if propose else None,
        "total_reel_tnd": total_tnd(ids) if ids else None,
        "latence_s": sortie.latence_s, "nb_appels_llm": sortie.nb_appels_llm, "tokens": sortie.tokens,
    }
    if propose:
        v = check_rules(ids, Besoins.depuis_requete(q))
        codes = [x.code for x in v]
        m["violations"] = len([c for c in codes if c not in CODES_BESOINS])   # compatibilité (R1-R6, structure)
        m["violations_besoins"] = len([c for c in codes if c in CODES_BESOINS])  # budget + besoins
        m["codes_violations"] = " ".join(codes)
        m["contraintes_ok"] = m["violations_besoins"] == 0
        m["config_valide_reelle"] = not codes
        # Fidélité : chaque pièce proposée est rattachée à une fiche citée ET vérifiable
        m["fidelite_pct"] = 100 * len([i for i in ids if i in sources and get_produit(i)]) / len(ids)
    else:
        m.update(violations=None, violations_besoins=None, contraintes_ok=None, config_valide_reelle=False,
                 fidelite_pct=None,
                 codes_violations=" ".join(v.code for v in check_rules(ids, Besoins.depuis_requete(q))) if ids else "")
    # Succès : configuration proposée et réellement valide si faisable, refus honnête sinon
    m["succes"] = (m["config_valide_reelle"] if faisable else refuse) and not erreur
    m["succes_faisable"] = m["succes"] if faisable else None   # config réellement valide (requêtes faisables)
    m["refus_honnete"] = refuse if not faisable else None      # refus correct (requêtes infaisables)
    m["faux_refus"] = refuse if faisable else None
    m["ecart_optimum_tnd"] = (m["total_reel_tnd"] - q["cout_min_tnd"]) if (faisable and m["config_valide_reelle"]) else None
    m["justification"] = sortie.justification[:300]
    return m


def executer_ou_relire(systeme: str, q: dict, rep: int, llm, forcer: bool) -> SortieSysteme | None:
    """Relit l'exécution en cache, sinon l'exécute (llm=None : mode --cache-seul, renvoie None)."""
    chemin = RUNS_DIR / f"{systeme}_{q['id']}_rep{rep}.json"
    if chemin.exists() and not forcer:
        return SortieSysteme(**json.loads(chemin.read_text(encoding="utf-8")))
    if llm is None:
        return None
    sortie = executer(systeme, q["query"], llm, sauver_trace=False)
    if sortie.erreur or sortie.latence_s > LATENCE_MAX_S:  # anomalie technique : non mise en cache, sera retentée
        return sortie
    chemin.write_text(json.dumps(sortie.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return sortie


def pct(serie) -> float | None:
    s = serie.dropna()
    return round(100 * s.astype(float).mean(), 1) if len(s) else None


def synthese(df: pd.DataFrame) -> pd.DataFrame:
    """Tableau 4 systèmes × critères. Les taux sont moyennés par répétition puis résumés (moyenne ± écart-type)."""
    # Les erreurs techniques (quota, 503) mesurent le fournisseur, pas l'architecture :
    # elles sont exclues des critères et comptées à part.
    lignes = []
    for s in [x for x in SYSTEMES if x in df.systeme.unique()]:
        d_tout = df[df.systeme == s]
        d = d_tout[d_tout.erreur == ""]
        par_rep = d.groupby("repetition")

        def moy_et(fn):
            vals = [v for v in (fn(g) for _, g in par_rep) if v is not None]
            if not vals:
                return "—"
            return f"{st.mean(vals):.1f}" + (f" ± {st.stdev(vals):.1f}" if len(vals) > 1 else "")

        lignes.append({
            "Système": LIBELLES[s],
            "Exécutions": len(d),
            "Configurations proposées (n)": int(d.propose.sum()),
            # Succès séparé : les deux populations de requêtes ne mesurent pas la même chose.
            "Succès requêtes faisables (%)": moy_et(lambda g: pct(g.succes_faisable)),
            "Refus correct requêtes infaisables (%)": moy_et(lambda g: pct(g.refus_honnete)),
            "Exactitude ids (%)": moy_et(lambda g: g.ids_existants_pct.dropna().mean() if g.ids_existants_pct.notna().any() else None),
            "Prix exacts (%)": moy_et(lambda g: pct(g.prix_exact)),
            "Respect contraintes (%)": moy_et(lambda g: pct(g.contraintes_ok)),
            "Violations / config": moy_et(lambda g: g.violations.dropna().mean() if g.violations.notna().any() else None),
            "Fidélité sources (%)": moy_et(lambda g: g.fidelite_pct.dropna().mean() if g.fidelite_pct.notna().any() else None),
            "Faux refus (%)": moy_et(lambda g: pct(g.faux_refus)),
            "Écart optimum (TND)": moy_et(lambda g: g.ecart_optimum_tnd.dropna().mean() if g.ecart_optimum_tnd.notna().any() else None),
            # Médiane : robuste aux nouvelles tentatives du fournisseur (quota, 503) ; le maximum reste affiché.
            "Latence médiane (s)": moy_et(lambda g: g.latence_s.median()),
            "Latence max (s)": f"{d.latence_s.max():.0f}" if len(d) else "—",
            "Appels LLM": moy_et(lambda g: g.nb_appels_llm.mean()),
            "Tokens": moy_et(lambda g: g.tokens.mean()),
            "Erreurs techniques (exclues)": int((d_tout.erreur != "").sum()),
        })
    return pd.DataFrame(lignes)


def graphiques(df: pd.DataFrame, suffixe: str = ""):
    df = df[df.erreur == ""]
    agg = df.groupby("systeme").agg(succes_f=("succes_faisable", lambda x: x.dropna().astype(float).mean()),
                                    refus_i=("refus_honnete", lambda x: x.dropna().astype(float).mean()),
                                    latence=("latence_s", "median"),
                                    appels=("nb_appels_llm", "mean"), tokens=("tokens", "mean"))
    agg = agg.reindex([s for s in SYSTEMES if s in agg.index])
    noms = [LIBELLES[s] for s in agg.index]
    fig, axes = plt.subplots(1, 5, figsize=(20, 3.8))
    for ax, (col, titre, fmt) in zip(axes, [("succes_f", "Succès, requêtes faisables (%)", 100),
                                           ("refus_i", "Refus correct, infaisables (%)", 100),
                                           ("latence", "Latence médiane (s)", 1),
                                           ("appels", "Appels LLM / requête", 1), ("tokens", "Tokens / requête", 1)]):
        vals = (agg[col] * fmt).fillna(0)
        ax.bar(noms, vals, color="#4C72B0")
        ax.set_title(titre)
        ax.tick_params(axis="x", rotation=20)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.0f}" if v >= 10 else f"{v:.1f}", ha="center", va="bottom", fontsize=8)
    fig.suptitle("Smart Shopping Agent — valeur ajoutée et coût (catalogue fictif)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / f"comparaison{suffixe}.png", dpi=120)

    piv = df.pivot_table(index="requete", columns="systeme", values="succes", aggfunc="mean")
    piv = piv[[s for s in SYSTEMES if s in piv.columns]]
    fig, ax = plt.subplots(figsize=(6, 0.4 * len(piv) + 1.5))
    ax.imshow(piv.values.astype(float), cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(piv.columns)), [LIBELLES[c] for c in piv.columns], rotation=20)
    ax.set_yticks(range(len(piv)), piv.index)
    for (i, j), v in pd.DataFrame(piv.values).stack().items():
        ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=8)
    ax.set_title("Succès par requête (faisable : config valide ; infaisable : refus)", fontsize=9)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / f"succes_par_requete{suffixe}.png", dpi=120)


def exporter_demo(df_runs: list[tuple[str, str, int, SortieSysteme]], requetes: dict):
    """Copie la 1re répétition de chaque (système, requête) dans demo_cache/ pour le mode rejeu."""
    DEMO_CACHE_DIR.mkdir(exist_ok=True)
    for s, qid, rep, sortie in df_runs:
        if rep == 1:
            (DEMO_CACHE_DIR / f"{qid}_{s}.json").write_text(
                json.dumps({"requete": requetes[qid]["query"], **sortie.model_dump()}, ensure_ascii=False, indent=2),
                encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repetitions", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true", help="2 requêtes (S04, S06), 1 répétition")
    ap.add_argument("--systemes", nargs="+", choices=list(SYSTEMES), default=list(SYSTEMES))
    ap.add_argument("--requetes", nargs="+", help="identifiants de requêtes (défaut : toutes)")
    ap.add_argument("--forcer", action="store_true", help="réexécuter même si un résultat est en cache")
    ap.add_argument("--cache-seul", action="store_true",
                    help="aucun appel LLM : synthèse à partir des exécutions déjà en cache")
    args = ap.parse_args()

    with open(QUERIES_PATH, encoding="utf-8") as f:
        requetes = {q["id"]: q for q in json.load(f)}
    ids_q = REQUETES_DRY_RUN if args.dry_run else (args.requetes or list(requetes))
    reps = 1 if args.dry_run else args.repetitions
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    lignes, runs = [], []
    for rep in range(1, reps + 1):
        llm = None if args.cache_seul else creer_llm(cache_nom=f"rep{rep}")
        for qid in ids_q:
            for s in args.systemes:
                sortie = executer_ou_relire(s, requetes[qid], rep, llm, args.forcer)
                if sortie is None:  # --cache-seul et exécution absente
                    continue
                m = mesurer(sortie, requetes[qid]) | {"repetition": rep}
                lignes.append(m)
                runs.append((s, qid, rep, sortie))
                etat = "OK " if m["succes"] else "KO "
                print(f"[rep {rep}] {qid} {LIBELLES[s]:12} {etat} viol={m['violations']} "
                      f"appels={m['nb_appels_llm']} t={m['latence_s']}s {m['erreur'][:80]}", flush=True)

    df = pd.DataFrame(lignes)
    suffixe = "_dry_run" if args.dry_run else ""
    df.to_csv(RESULTS_DIR / f"results{suffixe}.csv", index=False, encoding="utf-8")
    tab = synthese(df)
    n_ok = int((df.erreur == "").sum())
    md = (f"# Synthèse — {len(ids_q)} requêtes × {reps} répétition(s)\n\n"
          f"Catalogue fictif, règles heuristiques. Modèle : {LLM_PROVIDER} / {LLM_MODEL}, température 0.\n"
          f"Exécutions abouties : {n_ok} sur {len(ids_q) * reps * len(args.systemes)} prévues "
          "(erreurs techniques et exécutions manquantes exclues des critères).\n"
          "Valeurs : moyenne ± écart-type entre répétitions.\n\n"
          + tab.to_markdown(index=False) + "\n")
    (RESULTS_DIR / f"results_summary{suffixe}.md").write_text(md, encoding="utf-8")
    graphiques(df, suffixe)
    exporter_demo(runs, requetes)
    print("\n" + md)


if __name__ == "__main__":
    main()
