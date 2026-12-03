# État du projet — Smart Shopping Agent

> Point au 2026-12-03. Avancement estimé : **≈ 98 %**. Code écrit, testé et commité en local ; évaluation faite à 152 exécutions sur 156. Il reste 4 exécutions (quota gratuit de Gemini épuisé pour la journée) et le test du mode Direct dans le navigateur.

---

## 1. Ce qui a été réalisé

### Phase A — Données (commit `245e806`)
- `scripts/validate_catalog.py` vérifie le catalogue : schéma par catégorie, ids uniques, types, prix > 0, stock ≥ 0. Résultat : 50 produits valides, dont 6 en rupture.
- `data/fiches/*.md` : 50 fiches en français (usage, points forts, limites), **sans prix ni stock**, générées par `scripts/generer_fiches.py`. Les pièges (ruptures, paires DDR4/DDR5, `GPU-007` idéal mais hors budget) sont rédigés en miroir de leurs alternatives valides.
- `scripts/oracle.py` : force brute sur les 870 912 combinaisons, qui réutilise `src/rules.py`. **Ses résultats sont identiques aux valeurs de référence** : S01 1790, S02 2450, S03 3650, S04 2420, S07 3720, S08 1890, S09 2450 TND ; S05, S06 et S10 infaisables ; S06 deviendrait faisable à 2015 TND si l'on ignorait le stock.
- `data/test_queries.json` enrichi des champs `piege`, `cout_min_tnd` et `comportement_attendu`, et de 3 nouvelles requêtes : S11 et S12 en texte libre, S13 avec le piège GPU-007.
- Les identifiants existants sont conservés ; `SSD-006` (un HDD) est documenté.

### Phase B — Socle commun (commit `850c845`)
- `src/config.py` : constantes (`MARGE = 1.25`, `FORFAIT_AUTRES_W = 75`, `MAX_ITER = 5`) et table de correspondance des catégories.
- `src/catalog.py` : accès au catalogue, seule source de vérité.
- `src/rules.py` : règles R1 à R6 et besoins (niveau, compact, RAM, stockage, cœurs), implémentés une seule fois. Chaque violation a un code et un message en français.
- `src/index.py` : embeddings multilingues normalisés et FAISS en produit scalaire (équivalent au cosinus), avec index persisté.
- `src/schema.py` : sortie Pydantic commune aux 4 systèmes.
- `src/llm.py` : fabrique du LLM (`init_chat_model`), compteur d'appels et de tokens, cache SQLite.
- Syntaxe de LangChain, LangGraph et FAISS vérifiée dans le code source des versions installées ; versions épinglées dans `requirements.txt`.

### Phase C — Les 4 systèmes (commit `fbf5ac5`)
- `src/tools.py` : `search_products`, `check_compatibility`, `calculate_total`, `optimize_configuration`, plus `proposer_configuration`, un outil technique de soumission.
- `src/baselines.py` : LLM seul, et AI Agent (outils sans retrieval).
- `src/naive_rag.py` : 7 recherches FAISS (une par catégorie, k = 3), soit 21 fiches, puis un seul appel LLM ; prix et stock relus dans le JSON ; aucune vérification. Il remplace le top-12 global de la v1, qui ne couvrait pas les 7 catégories.
- `src/agentic_rag.py` : `StateGraph` explicite `planifier → agent ⇄ outils → verifier → (agent | repondre)`, avec boucle de correction (5 itérations au maximum), garde-fou de sortie et trace JSON.
- `src/cli.py` : point d'entrée unique en ligne de commande.

### Phase D — Évaluation (commits `478f70c`, `a3246d7`)
- `scripts/eval.py` : 4 systèmes × 13 requêtes × 3 répétitions, avec les options `--dry-run`, `--cache-seul` et `--forcer`.
- Tous les critères sont calculés par le code : exactitude des ids et des prix, respect des contraintes, violations, fidélité aux sources, refus honnête, faux refus, écart à l'optimum, latence (médiane et maximum), appels LLM, tokens.
- Cache sur disque à deux niveaux : `results/runs/` et `llm_cache/`. Les erreurs techniques sont exclues des critères et comptées à part.
- Sorties : `results/results.csv`, `results/results_summary.md` et des graphiques PNG.

### Phase E — Interface (commit `d4a6e2e`)
- `app.py` (Streamlit) :
  - choix d'un système, ou comparaison des 4 côte à côte ;
  - onglets Configuration, Règles vérifiées et Trace de l'agent ;
  - bandeau « catalogue fictif, règles heuristiques ».
- **Mode rejeu hors ligne**, à partir de `demo_cache/` : aucune clé ni aucun réseau nécessaire.

### Phase F — Finition (commit `9c8da86`)
- `README.md` complet en français.
- `NOTES_IMPLEMENTATION.md` : tous les écarts et hypothèses.
- **Vérifié dans un environnement virtuel vierge** : installation OK, `pip check` sans conflit, 50 tests sur 50, oracle, `eval --dry-run` et démarrage de Streamlit.

### Configuration du LLM
- Fournisseur `google_genai`, modèle **`gemini-3.5-flash-lite`**, température 0.
- `gemini-2.5-flash` n'est plus ouvert aux nouveaux comptes, et `gemini-3.5-flash` était saturé (erreurs 503).
- La clé est dans `.env`, exclu de Git. Il a été vérifié qu'aucune clé n'apparaît dans l'historique.

### Résultats de l'évaluation (152 exécutions sur 156)

| Système | Configurations proposées | Succès, faisables | Refus correct, infaisables | Prix exacts | Violations / config | Faux refus | Écart optimum | Latence médiane | Appels LLM | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM seul | 0 / 39 | 0 % | 100 % | — | — | 93 % | — | 2,3 s | 1 | ≈ 520 |
| Naive RAG | 18 / 39 | 17 % | 100 % | 7 % | 0,2 | 20 % | +417 TND | 3,3 s | 1 | ≈ 2 700 |
| AI Agent | 23 / 37 | 82 % | 100 % | 100 % | 0 | 18 % | +339 TND | 30 s | ≈ 11 | ≈ 20 300 |
| **Agentic RAG** | 27 / 37 | **97 %** | **100 %** | **100 %** | **0** | **3 %** | +322 TND | 21 s | ≈ 10 | ≈ 41 200 |

**Constats pour la discussion**
- **LLM seul** : il refuse presque toujours, faute de catalogue.
- **Naive RAG** (par catégorie, 21 fiches) : il propose enfin des configurations, mais sans vérification ; ses totaux annoncés sont faux dans 17 cas sur 18, ce qui cache des dépassements de budget (S07, S11, S12, S13) et des violations R4 et R2.
- **AI Agent** : il sonde le catalogue via les outils de vérification (ids prévisibles), ce qui contredit l'hypothèse de `context.md` ; faux refus systématique sur S07.
- **Agentic RAG** : 0 violation, refus corrects, un seul faux refus (S07, 1 répétition sur 3) ; surcoût moyen de 322 TND par rapport à l'optimum ; environ 10 appels et 41 000 tokens par requête.

---

## 2. Ce qu'il reste exactement à faire

Déjà fait : toutes les corrections demandées, l'évaluation (152 exécutions sur 156), la mise à jour du README et le commit local.

| # | Tâche | Qui | Durée |
|---|---|---|---|
| 1 | Après la remise à zéro du quota Gemini (vers 9 h, heure locale), lancer `.venv\Scripts\python -m scripts.eval` : il ne refait que les **4 exécutions manquantes** (répétition 3 de S11 et S12, AI Agent et Agentic RAG), environ 40 appels | Claude ou binôme | ≈ 5 min |
| 2 | Si les chiffres bougent, reporter `results/results_summary.md` dans le README et ce fichier, puis commit local | Claude | 5 min |
| 3 | Tester une requête en mode **Direct** dans l'interface Streamlit | Binôme (navigateur) | 2 min |

**Optionnel** : faire chiffrer le minimum atteignable dans les refus de l'agent. Si vous l'adoptez, relancer l'évaluation complète avec `--forcer`, ce qui demande un quota payant.

---

## 3. Comment lancer le projet

Toutes les commandes se lancent depuis `c:\Users\Lenovo\Desktop\RAG`.

### Installation (première fois seulement)
```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Ouvrir `.env` et renseigner `GOOGLE_API_KEY=...`.
**Ne jamais écrire la clé dans `.env.example`** : ce fichier est versionné.

Au premier usage, le modèle d'embedding (≈ 470 Mo) est téléchargé depuis Hugging Face.

### Commandes utiles (environnement activé)
| Objectif | Commande |
|---|---|
| Lancer les tests | `python -m pytest` |
| Valider le catalogue | `python -m scripts.validate_catalog` |
| Afficher la vérité terrain (oracle) | `python -m scripts.oracle` |
| Reconstruire l'index FAISS | `python -m src.index` |
| Lancer un système sur une requête | `python -m src.cli --systeme agentic_rag "PC 1440p compact, budget 2800 TND"` |
| Comparer les 4 systèmes | `python -m src.cli --systeme tous "PC 1440p, budget 2200 TND"` |
| Évaluation rapide (2 requêtes) | `python -m scripts.eval --dry-run` |
| Évaluation complète / reprise | `python -m scripts.eval` |
| Synthèse sans aucun appel LLM | `python -m scripts.eval --cache-seul` |

Valeurs possibles de `--systeme` : `llm_seul`, `naive_rag`, `ai_agent`, `agentic_rag`, `tous`.

### Démo Streamlit
```
streamlit run app.py
```
Ouvrir ensuite http://localhost:8501.
- **Mode rejeu hors ligne** (par défaut, sans réseau ni clé) : choisir « Comparer les 4 », puis une requête enregistrée.
  - **S06** : le piège de la rupture de `GPU-008`.
  - **S04** : la boucle de l'agent, à voir dans l'onglet Trace.
  - **S07** : une limite visible (faux refus).
- **Mode direct** : saisir une demande et un budget, puis cliquer sur « Lancer ». Ce mode consomme le quota Gemini.
- Pour arrêter le serveur : `Ctrl+C`.

### Où trouver les résultats
- `results/results_summary.md` : tableau 4 systèmes × critères, prêt pour les slides.
- `results/comparaison.png`, `results/succes_par_requete.png` : graphiques.
- `results/results.csv` : détail de chaque exécution.
- `traces/` : traces JSON des exécutions lancées en ligne de commande.
