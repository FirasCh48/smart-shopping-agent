# État du projet — Smart Shopping Agent

> Point au 2026-12-02. Avancement estimé : **≈ 90 %**. Tout le code est écrit, testé et commité en local. Il reste à terminer l'évaluation, bloquée par le quota gratuit de Gemini.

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

### Résultats intermédiaires (60 exécutions sur 156, après invalidation du Naive RAG, de S03 et d'une exécution aberrante)

| Système | Succès, faisables | Refus correct, infaisables | Violations | Faux refus | Appels LLM | Tokens |
|---|---|---|---|---|---|---|
| LLM seul (0 configuration proposée) | 0 % | 100 % | — | 94 % | 1 | ≈ 520 |
| Naive RAG | à relancer | à relancer | | | 1 | |
| AI Agent | 90 % | 100 % | 0 | 10 % | ≈ 9 | ≈ 17 300 |
| **Agentic RAG** | **95 %** | **100 %** | **0** | 5 % | ≈ 9 | ≈ 36 000 |

**Constats pour la discussion**
- **LLM seul** : il refuse presque toujours, faute de catalogue.
- **Naive RAG** (v1, top-12 global) : il ne couvrait pas les 7 catégories, d'où le passage à une recherche par catégorie.
- **AI Agent** : il sonde le catalogue via les outils de vérification, ce qui contredit l'hypothèse de `context.md`.
- **Agentic RAG** : aucune violation, mais un faux refus (S07) et un surcoût moyen de 315 TND par rapport à l'optimum.

---

## 2. Ce qu'il reste exactement à faire

Déjà fait : les corrections demandées (Naive RAG par catégorie, succès séparé en deux colonnes, texte de S03, note dans `context.md`, seuil de latence de 600 s, métriques limitées aux configurations proposées) et l'invalidation ciblée du cache.

| # | Tâche | Qui | Durée |
|---|---|---|---|
| 1 | Attendre la remise à zéro du quota Gemini (vers 9 h, heure locale), **ou** activer la facturation dans Google AI Studio | Binôme | — |
| 2 | Relancer l'évaluation : `.venv\Scripts\python -m scripts.eval`. Elle ne fait que les **96 exécutions absentes du cache** : Naive RAG (39), S03 (tous systèmes), `ai_agent_S10_rep2` (latence aberrante) et les exécutions manquantes, soit ≈ 460 appels | Claude ou binôme | ≈ 20 min |
| 3 | Si le journal affiche encore des erreurs de quota (le total est proche de la limite de 500/jour), relancer **la même commande** le lendemain | Claude ou binôme | — |
| 4 | Remplacer le tableau « Résultats intermédiaires » du `README.md` par les chiffres de `results/results_summary.md` | Claude | 5 min |
| 5 | Tester une requête en mode **Direct** dans l'interface Streamlit | Binôme (navigateur) | 2 min |
| 6 | Commit final en local (pas de push) | Claude ou binôme | 1 min |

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
