# Smart Shopping Agent — RAG & Agentic Systems

> Mini-projet de l'exposé « RAG & Agentic Systems » (module AdML, ISAMM).
> **Catalogue fictif** (marque SimuPC, prix inventés) et **règles heuristiques pédagogiques** : ce n'est pas un vrai configurateur.

## Objectif

Mesurer, sur un même jeu de requêtes, ce qu'apporte et ce que coûte chaque niveau d'architecture pour assembler un PC gaming sous contrainte de budget (TND) :

| Système | Accès au catalogue | Outils | Boucle |
|---|---|---|---|
| **LLM seul** | non | non | non |
| **Naive RAG** | 7 recherches FAISS (une par catégorie, k = 3) → 21 fiches dans le prompt | non | non |
| **AI Agent** | non | `check_compatibility`, `calculate_total` | oui (≤ 5) |
| **Agentic RAG** | via `search_products` | les 4 outils | oui (≤ 5) |

Les 4 systèmes utilisent le même LLM (température 0), la même consigne de base et renvoient le même objet Pydantic (`src/schema.py`). Seule l'architecture change.

## Principes

1. **`data/catalog.json` est la seule source de vérité.** L'index FAISS sert uniquement à *trouver* des produits ; les fiches indexées ne contiennent ni prix ni stock.
2. **Les règles sont du code** (`src/rules.py`), écrites une seule fois et réutilisées par les outils, l'oracle, l'évaluation et l'interface. Aucune vérification n'est confiée au LLM.
3. **Aucune limite n'est masquée** : l'évaluation calcule tout par le code, y compris les échecs de l'Agentic RAG.

## Règles (heuristiques)

| # | Règle |
|---|---|
| R1 | `cpu.socket == carte_mere.socket` |
| R2 | `ram.type_ram == carte_mere.type_ram` |
| R3 | `carte_mere.format ∈ boitier.formats_acceptes` |
| R4 | `gpu.longueur_mm ≤ boitier.longueur_gpu_max_mm` |
| R5 | `psu.puissance_w ≥ MARGE × (cpu.tdp_w + gpu.tdp_w + FORFAIT_AUTRES_W)` avec **`MARGE = 1.25`**, **`FORFAIT_AUTRES_W = 75`** |
| R6 | `stock > 0` pour chaque pièce ; `total ≤ budget` |

Besoins : niveau GPU (`1080p < 1440p < 4K`, un niveau supérieur convient), boîtier compact, RAM ≥ 16 Go et stockage ≥ 500 Go par défaut (1 To = 1000 Go, un HDD est accepté), cœurs CPU minimum (optionnel). Objectif : la configuration valide **la moins chère**. Une configuration = 7 pièces, une par catégorie.

## Architecture

```
data/      catalog.json · test_queries.json · fiches/*.md (50 fiches, sans prix ni stock)
src/       config.py      constantes (R5, MAX_ITER, modèles)
           catalog.py     accès au catalogue, normalisation des catégories
           rules.py       règles R1–R6 + besoins -> liste de violations (code + message)
           index.py       embeddings + FAISS (cosinus), persisté dans index_faiss/
           schema.py      sortie commune (Pydantic)
           llm.py         fabrique du LLM (init_chat_model) + compteur d'appels/tokens + cache SQLite
           prompts.py     consigne de base partagée
           tools.py       search_products, check_compatibility, calculate_total, optimize_configuration
           baselines.py   LLM seul, AI Agent
           naive_rag.py   Naive RAG
           agentic_rag.py graphe LangGraph (StateGraph explicite)
           systemes.py    exécution + mesures (latence, appels, tokens, trace)
           cli.py         point d'entrée en ligne de commande
scripts/   validate_catalog.py · generer_fiches.py · oracle.py · eval.py
app.py     interface Streamlit (mode direct + mode rejeu hors ligne)
tests/     pytest (règles, données/oracle, outils, graphe avec faux LLM)
```

### Graphe de l'Agentic RAG

```
START → planifier → agent ⇄ outils
                      │ proposer_configuration
                      ▼
                   verifier ──(violations et itération < 5)──► agent   (boucle de correction)
                      │ valide | refus | 5 itérations
                      ▼
                   repondre → END
```

- **planifier** : le LLM extrait les besoins vérifiables (budget, niveau, compact, RAM, stockage, cœurs).
- **agent** : le LLM recherche (`search_products`), choisit, vérifie, totalise, optimise, puis appelle `proposer_configuration`.
- **verifier** : `check_rules` (code) tranche ; chaque passage compte une itération (`MAX_ITER = 5`).
- **repondre** : le LLM rédige la réponse ; un garde-fou du graphe garantit que seule une configuration vérifiée sort comme valide, sinon c'est un refus qui nomme la contrainte bloquante.

L'**AI Agent** utilise le même graphe sans `search_products` ni `optimize_configuration` : il doit deviner les ids.

## Installation

Python **3.12.3**.

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS : source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # puis renseigner la clé GOOGLE_API_KEY (Gemini par défaut)
```

Le premier usage télécharge le modèle d'embedding `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (≈ 470 Mo) depuis Hugging Face.

## Commandes

```bash
python -m scripts.validate_catalog          # valide le catalogue
python -m scripts.oracle                    # vérité terrain (coût minimal, nb de solutions…)
python -m scripts.generer_fiches            # régénère data/fiches/
python -m src.index                         # construit l'index FAISS
python -m pytest                            # tests

python -m src.cli --systeme agentic_rag "PC 1440p compact, budget 2800 TND"
python -m src.cli --systeme tous "PC 1440p, budget 2200 TND"

python -m scripts.eval --dry-run            # 2 requêtes, 1 répétition
python -m scripts.eval --repetitions 3      # évaluation complète
streamlit run app.py                        # interface (mode rejeu : sans réseau)
```

Les résultats sont écrits dans `results/` (`results.csv`, `results_summary.md`, graphiques). Les exécutions sont mises en cache (`results/runs/`, `llm_cache/`) : relancer l'évaluation ne refacture pas les appels déjà faits (`--forcer` pour réexécuter). La première répétition est copiée dans `demo_cache/` pour le mode rejeu.

## Données et vérité terrain

- 50 produits, 7 catégories, 6 ruptures de stock (`CPU-007`, `MB-007`, `RAM-007`, `GPU-008`, `SSD-005`, `CASE-006`).
- **`SSD-006` est en réalité un HDD** de 2 To : l'identifiant est conservé car il figure dans les exemples du jeu de test.
- 13 requêtes : 10 d'origine (S05, S06, S10 infaisables) + S11, S12 (texte libre) + S13 (produit « idéal » `GPU-007` hors budget).
- L'oracle énumère les 870 912 combinaisons (élagage par paires incompatibles) : coûts minimaux S01 1790, S02 2450, S03 3650, S04 2420, S07 3720, S08 1890, S09 2450, S11 2910, S12 1790, S13 3520 TND. S06 serait faisable à 2015 TND sans le piège de rupture `GPU-008`.

## Évaluation

Critères calculés par le code : exactitude des ids et des prix annoncés, respect des contraintes (budget et besoins), nombre de violations de compatibilité, fidélité aux sources (chaque pièce proposée citée dans `sources_ids` et vérifiable), succès sur les requêtes faisables et refus correct sur les infaisables (S05, S06, S10) **mesurés séparément**, faux refus, écart au coût minimal de l'oracle, latence, appels LLM, tokens.

## Résultats

> **152 exécutions abouties sur 156 prévues** (13 requêtes × 4 systèmes × 3 répétitions). Les 4 manquantes (répétition 3 de S11 et S12 pour l'AI Agent et l'Agentic RAG) ont échoué sur le quota gratuit de Gemini (500 requêtes/jour) ou sur des coupures réseau ; leurs répétitions 1 et 2 sont prises en compte. Pour les compléter : `python -m scripts.eval` (seules les exécutions absentes du cache sont faites). Tableau complet : [results/results_summary.md](results/results_summary.md).

Modèle : `google_genai / gemini-3.5-flash-lite`, température 0 ; 13 requêtes (10 faisables, 3 infaisables : S05, S06, S10).

| Système | Configurations proposées (n) | Succès, requêtes faisables | Refus correct, requêtes infaisables | Exactitude ids / prix | Violations / config | Faux refus | Écart à l'optimum | Latence médiane | Appels LLM | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM seul | 0 / 39 | 0 % | 100 % | — | — | 93 % | — | 2,3 s | 1 | ≈ 520 |
| Naive RAG | 18 / 39 | 17 % | 100 % | 100 % / 7 % | 0,2 | 20 % | +417 TND | 3,3 s | 1 | ≈ 2 700 |
| AI Agent | 23 / 37 | 82 % | 100 % | 100 % / 100 % | 0 | 18 % | +339 TND | 30 s | ≈ 11 | ≈ 20 300 |
| **Agentic RAG** | 27 / 37 | **97 %** | **100 %** | **100 % / 100 %** | **0** | **3 %** | +322 TND | 21 s | ≈ 10 | ≈ 41 200 |

Respect des contraintes (budget et besoins) parmi les configurations proposées : Naive RAG 51 %, AI Agent et Agentic RAG 100 %. Fidélité aux sources : 100 % pour les trois systèmes qui proposent.

Les métriques de configuration (exactitude, prix, contraintes, violations, fidélité, écart à l'optimum) ne portent que sur les exécutions qui **proposent** une configuration ; « — » s'il n'y en a aucune. Une exécution de plus de 600 s est une anomalie technique : elle est exclue et sera refaite.

Le succès est mesuré **séparément** sur les deux populations. Un système qui refuse tout obtient 100 % sur les requêtes infaisables et 0 % sur les requêtes faisables (cas du LLM seul) : un score global unique masquerait ce comportement.

![Comparaison](results/comparaison.png)

**Lecture**

- **LLM seul** : sans catalogue, `gemini-3.5-flash-lite` refuse presque toujours. Il réussit donc les requêtes infaisables « par défaut » et échoue sur toutes les faisables. Avec `gemini-3.5-flash`, il inventait au contraire une configuration incompatible (3 violations sur S04).
- **Naive RAG** : la recherche par catégorie (7 × k = 3, soit 21 fiches) corrige le défaut de la v1 (top-12 global, qui ne couvrait pas les 7 catégories et menait à 0 % de succès). Le modèle propose désormais une configuration dans 18 exécutions sur 39, mais **sans vérification** : il annonce un total faux dans 17 cas sur 18 (presque toujours sous-estimé, jusqu’à −870 TND), ce qui masque des **dépassements de budget** (S07, S11, S12, S13), et commet des violations de compatibilité (R4 longueur GPU sur S03, R2 type de RAM sur S02). Il ne réussit que S01 et S02, avec +260 et +730 TND par rapport à l'optimum.
- **AI Agent** : contrairement à l'hypothèse de départ, il ne s'arrête pas aux « id inconnu ». Il **sonde le catalogue via les identifiants prévisibles** (`CPU-001`…) : `check_compatibility` et `calculate_total` lui renvoient attributs et prix. Les outils de vérification deviennent un canal de recherche détourné. Le procédé est efficace sur 50 produits aux ids séquentiels (0 violation, prix exacts), mais ne serait pas transposable à un vrai catalogue. Il refuse à tort S07 dans les 3 répétitions, et sa latence est la plus instable (max 119 s).
- **Agentic RAG** : seul système à cumuler 0 violation, prix exacts, refus correct des 3 requêtes infaisables (S06 compris, piège de rupture `GPU-008`) et presque aucun faux refus. Il reste des **échecs visibles** : un faux refus sur S07 (1 répétition sur 3, raisonnement erroné sur les sockets) et un surcoût moyen de +322 TND par rapport à l'optimum (il respecte les contraintes sans minimiser le coût). Ses refus nomment la contrainte bloquante sans chiffrer le minimum atteignable.
- **Coût** : l'Agentic RAG fait environ 10 fois plus d'appels LLM que les systèmes à un appel, consomme 15 fois plus de tokens que le Naive RAG (80 fois plus que le LLM seul) et met environ 6 fois plus de temps.

## Limites et hypothèses

- Catalogue fictif et règles heuristiques : un vrai configurateur tiendrait compte des connecteurs, du refroidissement, du nombre de slots, etc.
- Même à température 0, une API ne garantit pas le déterminisme : chaque requête est exécutée 3 fois (moyenne ± écart-type).
- La latence dépend du réseau et du fournisseur ; les tokens et appels mesurent mieux le coût relatif.
- Écarts et hypothèses détaillés : [NOTES_IMPLEMENTATION.md](NOTES_IMPLEMENTATION.md).
