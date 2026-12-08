"""Interface Streamlit — Smart Shopping Agent.

Lancement : streamlit run app.py
Deux modes :
- Direct : appelle le LLM (clé API requise dans .env) ;
- Rejeu hors ligne : relit des réponses enregistrées dans demo_cache/ (aucun réseau).
"""
import json

import pandas as pd
import streamlit as st

from src.catalog import get_produit
from src.config import (DEMO_CACHE_DIR, EMBEDDING_MODEL, FORFAIT_AUTRES_W, LLM_MODEL, LLM_PROVIDER, MARGE,
                        MAX_ITER, QUERIES_PATH)
from src.rules import Besoins, check_rules, total_tnd
from src.schema import SortieSysteme
from src.systemes import LIBELLES, SYSTEMES

REGLES = [
    ("R1_SOCKET", "R1 · socket CPU = socket carte mère"),
    ("R2_TYPE_RAM", "R2 · type RAM = type carte mère"),
    ("R3_FORMAT", "R3 · format carte mère accepté par le boîtier"),
    ("R4_LONGUEUR_GPU", "R4 · longueur GPU ≤ maximum du boîtier"),
    ("R5_ALIMENTATION", f"R5 · PSU ≥ {MARGE} × (TDP CPU + TDP GPU + {FORFAIT_AUTRES_W} W)"),
    ("R6_STOCK", "R6 · toutes les pièces en stock"),
    ("R6_BUDGET", "R6 · total ≤ budget"),
    ("B_NIVEAU", "Besoin · niveau GPU"), ("B_COMPACT", "Besoin · boîtier compact"),
    ("B_RAM", "Besoin · RAM minimale"), ("B_STOCKAGE", "Besoin · stockage minimal"),
    ("B_COEURS", "Besoin · cœurs CPU"),
]
STRUCTURE = {"ID_INCONNU", "CATEGORIE_MANQUANTE", "CATEGORIE_EN_DOUBLE"}

st.set_page_config(page_title="Smart Shopping Agent", layout="wide")
st.title("Smart Shopping Agent")
st.warning("**Catalogue fictif** (marque SimuPC, prix inventés) — les règles de compatibilité sont des "
           "**heuristiques pédagogiques**, pas un vrai configurateur.")


@st.cache_data
def requetes_test() -> dict:
    with open(QUERIES_PATH, encoding="utf-8") as f:
        return {q["id"]: q for q in json.load(f)}


@st.cache_resource
def llm():
    from src.llm import creer_llm
    return creer_llm()


# --- Barre latérale -------------------------------------------------------------
with st.sidebar:
    mode = st.radio("Mode", ["Rejeu hors ligne", "Direct (API LLM)"])
    st.markdown("**Paramètres**")
    st.markdown(f"- R5 : `MARGE = {MARGE}`, `FORFAIT_AUTRES_W = {FORFAIT_AUTRES_W}`\n"
                f"- Itérations max de l'agent : `{MAX_ITER}`\n"
                f"- LLM : `{LLM_PROVIDER or '?'} / {LLM_MODEL or '?'}` (température 0)\n"
                f"- Embeddings : `{EMBEDDING_MODEL.split('/')[-1]}`")

choix_sys = st.selectbox("Système", ["Comparer les 4"] + [LIBELLES[s] for s in SYSTEMES])
systemes = list(SYSTEMES) if choix_sys == "Comparer les 4" else [k for k, v in LIBELLES.items() if v == choix_sys]

# --- Saisie ---------------------------------------------------------------------
sorties: dict[str, SortieSysteme] = {}
besoins = Besoins()
if mode == "Rejeu hors ligne":
    disponibles = sorted({p.stem.split("_")[0] for p in DEMO_CACHE_DIR.glob("*.json")})
    if not disponibles:
        st.error("Aucune réponse enregistrée dans demo_cache/ : lancez d'abord `python -m scripts.eval`.")
        st.stop()
    rq = requetes_test()
    qid = st.selectbox("Requête enregistrée", disponibles,
                       format_func=lambda i: f"{i} — {rq[i]['query']}" if i in rq else i)
    if qid in rq:
        besoins = Besoins.depuis_requete(rq[qid])
        cout = rq[qid]["cout_min_tnd"]
        st.caption(f"Piège visé : {rq[qid]['piege']} · Attendu : {rq[qid]['comportement_attendu']} "
                   f"· Coût minimal (oracle) : {f'{cout} TND' if cout is not None else 'aucun (requête infaisable)'}")
    for s in systemes:
        f = DEMO_CACHE_DIR / f"{qid}_{s}.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            d.pop("requete", None)
            sorties[s] = SortieSysteme(**d)
else:
    col1, col2 = st.columns([4, 1])
    requete = col1.text_area("Votre demande", "PC gaming 1440p avec boîtier compact", height=80)
    budget = col2.number_input("Budget (TND)", min_value=0, value=2800, step=100)
    if st.button("Lancer", type="primary"):
        from src.systemes import executer
        texte = f"{requete} Budget : {budget} TND."
        besoins = Besoins(budget_tnd=budget)
        try:
            modele = llm()
        except RuntimeError as e:
            st.error(str(e))
            st.stop()
        for s in systemes:
            with st.spinner(f"{LIBELLES[s]} en cours…"):
                sorties[s] = executer(s, texte, modele)
        st.session_state["dernier"] = (sorties, besoins)
    elif "dernier" in st.session_state:
        sorties, besoins = st.session_state["dernier"]


# --- Affichage d'un résultat -----------------------------------------------------
def besoins_effectifs(sortie: SortieSysteme, defaut: Besoins) -> Besoins:
    """En mode direct, on reprend les besoins extraits par le planificateur s'ils existent."""
    if mode.startswith("Direct"):
        for e in sortie.trace:
            if e.get("etape") == "planifier" and e.get("besoins"):
                b = dict(e["besoins"])
                b["budget_tnd"] = defaut.budget_tnd or b.get("budget_tnd")
                return Besoins(**b)
    return defaut


def afficher(sortie: SortieSysteme, b: Besoins, compact: bool = False):
    if sortie.erreur:
        st.error(f"Erreur technique : {sortie.erreur}")
    m1, m2, m3 = st.columns(3)
    # En comparaison (4 colonnes étroites), valeurs arrondies pour qu'elles ne soient pas tronquées.
    m1.metric("Latence", f"{sortie.latence_s:.0f} s" if compact else f"{sortie.latence_s:.1f} s")
    m2.metric("Appels LLM", sortie.nb_appels_llm)
    m3.metric("Tokens", f"{sortie.tokens / 1000:.0f} k" if compact and sortie.tokens >= 10000 else sortie.tokens)
    onglets = st.tabs(["Configuration", "Règles vérifiées", "Trace de l'agent"])
    with onglets[0]:
        if not sortie.ids:
            st.info("**Refus** : aucune configuration proposée.")
        else:
            lignes = []
            for i in sortie.ids:
                p = get_produit(i)
                lignes.append({"id": i, "catégorie": p["cat"] if p else "?", "modèle": p["modele"] if p else "INCONNU",
                               "prix catalogue (TND)": p["prix_tnd"] if p else None, "stock": p["stock"] if p else None})
            st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)
            reel = total_tnd(sortie.ids)
            ecart = "" if sortie.total_annonce_tnd is None or abs(sortie.total_annonce_tnd - reel) < 0.5 else " ⚠️ écart"
            st.markdown(f"**Total annoncé :** {sortie.total_annonce_tnd} TND · **Total catalogue :** {reel:.0f} TND{ecart}")
        st.markdown(f"**Justification :** {sortie.justification}")
        st.markdown(f"**Sources (ids des fiches) :** {', '.join(sortie.sources_ids) or '—'}")
    with onglets[1]:
        if not sortie.ids:
            st.write("Pas de configuration à vérifier.")
        else:
            codes = {}
            for v in check_rules(sortie.ids, b):
                codes.setdefault(v.code, []).append(v.message)
            for code in STRUCTURE & codes.keys():
                st.error(f"{code} : {' / '.join(codes[code])}")
            for code, libelle in REGLES:
                st.markdown(f"{'❌' if code in codes else '✅'} {libelle}"
                            + (f" — {' / '.join(codes[code])}" if code in codes else ""))
            st.caption("Vérification faite par le code (src/rules.py), indépendamment de ce qu'affirme le système.")
    with onglets[2]:
        if not sortie.trace:
            st.write("Pas de trace (système sans boucle).")
        for k, e in enumerate(sortie.trace, 1):
            titre = f"{k}. {e.get('etape')}"
            if e.get("etape") == "outil":
                titre += f" · {e.get('outil')}"
            if e.get("etape") == "verifier":
                titre += f" · itération {e.get('iteration')} · {e.get('statut')}"
            with st.expander(titre):
                st.json(e)


if sorties:
    if len(sorties) == 1:
        s, sortie = next(iter(sorties.items()))
        st.subheader(LIBELLES[s])
        afficher(sortie, besoins_effectifs(sortie, besoins))
    else:
        cols = st.columns(len(sorties))
        for col, (s, sortie) in zip(cols, sorties.items()):
            with col:
                st.subheader(LIBELLES[s])
                afficher(sortie, besoins_effectifs(sortie, besoins), compact=True)
