# Notes d'implémentation — écarts et hypothèses

Ce fichier consigne les écarts par rapport à `context.md` / `demarche.md` et les hypothèses prises pendant le développement. `context.md` et `demarche.md` ne sont pas modifiés.

## Phase A — Données

| # | Sujet | Décision | Écart ? |
|---|---|---|---|
| A1 | Emplacement des données | `catalog.json` et `test_queries.json` déplacés dans `data/` (arborescence cible de `demarche.md`). | Non |
| A2 | Casse des catégories | JSON inchangé ; table `CATEGORIE_ALIAS` dans `src/config.py` → catégories canoniques `cpu, carte_mere, ram, gpu, stockage, psu, boitier` (champ `cat` ajouté au chargement). | Non |
| A3 | `capacite_go` du stockage | Homonyme du champ RAM ; conservé tel quel dans le JSON, l'accès se fait toujours par catégorie (`rules.stockage_ok`). Pas de renommage, pour ne pas toucher aux données. | Mineur (demarche.md proposait un renommage) |
| A4 | `coeurs` vs `cœurs` | Le JSON utilise `coeurs` (sans ligature) ; conservé. | Non |
| A5 | `SSD-006` est un HDD | Identifiant conservé (il apparaît dans les exemples S02, S03, S09). Documenté dans sa fiche (« malgré l'identifiant SSD-006, c'est un HDD »), le README et ici. | Non |
| A6 | Fiches | `data/fiches/<id>.md` générées par `scripts/generer_fiches.py` : texte rédigé à la main (usage, points forts, limites) + attributs techniques lus dans le JSON. Aucun prix ni stock (vérifié par un test). Les produits en rupture (`CPU-007`, `MB-007`, `RAM-007`, `GPU-008`, `SSD-005`, `CASE-006`) ont un texte quasi identique à leur alternative valide ; paires DDR4/DDR5 rédigées en miroir ; `GPU-007` présenté comme « le choix idéal ». | Non |
| A7 | Nombre de combinaisons | Le catalogue donne 8×8×7×9×6×6×6 = **870 912** combinaisons (et non ~1,4 M). L'oracle élague par paires incompatibles avec les prédicats de `src/rules.py`, ce qui revient au même résultat ; la meilleure configuration est contre-vérifiée par `check_rules`. Exécution < 1 s. | Chiffre corrigé |
| A8 | Valeurs de l'oracle | Identiques aux références : S01 1790, S02 2450, S03 3650, S04 2420, S07 3720, S08 1890, S09 2450 ; S05/S06/S10 infaisables ; S06 à 2015 TND sans stock. Les 7 exemples fournis sont exactement les configurations optimales. | Non |
| A9 | Nouvelles requêtes | S11 (texte libre, 8 cœurs, 32 Go, 1440p, 3200 TND, optimum 2910) ; S12 (texte libre, salon compact Full HD, 1900 TND, optimum 1790) ; S13 (4K « très haut de gamme », 4000 TND : `GPU-007` mène à ≥ 4670 TND, optimum 3520 avec `GPU-006`). | Voir A10 |
| A10 | Besoin `coeurs_min` | Ajouté (optionnel) à `Besoins` pour rendre vérifiable « au moins 8 cœurs » (S11). `context.md` liste niveau/compact/RAM/stockage ; c'est une extension, pas une contradiction (demarche.md cite « je veux 8 cœurs »). | Extension |
| A11 | Champs ajoutés à `test_queries.json` | `type_requete`, `piege`, `cout_min_tnd`, `comportement_attendu`. Champs existants inchangés. | Non |

## Phase B — Socle commun

| # | Sujet | Décision | Écart ? |
|---|---|---|---|
| B1 | Vérification des API | Signatures de `init_chat_model`, `SQLiteCache`, `FAISS.from_documents/load_local/similarity_search_with_score`, `HuggingFaceEmbeddings`, `tool(parse_docstring=True)`, `StateGraph.add_conditional_edges` vérifiées dans le code source des versions installées ; FAISS crée bien un `IndexFlatIP` avec `MAX_INNER_PRODUCT`. | Non |
| B2 | `langchain-community` | Le paquet est annoncé « en fin de vie » (avertissement à l'import). Conservé pour `FAISS` et `SQLiteCache`, faute d'équivalent stable épinglé ; à migrer si une intégration autonome sort. | Mineur |
| B3 | Compteur LLM | Callback `CompteurLLM` (`on_chat_model_start` + `usage_metadata`). Vérifié : un appel servi par le cache SQLite est compté avec ses tokens d'origine (coût de l'architecture), sans être refacturé. Les tokens incluent les tokens de raisonnement de Gemini. | Non |
| B4 | Index | 1 fiche = 1 chunk, métadonnées `id` et `cat` ; `fetch_k=60` pour que le filtre de catégorie ne manque jamais de candidats (50 fiches). | Non |

## Phase C — Systèmes

| # | Sujet | Décision | Écart ? |
|---|---|---|---|
| C1 | LLM | **Gemini via `google_genai`, modèle `gemini-3.5-flash-lite`**. `gemini-2.5-flash` (choisi au départ) n'est plus ouvert aux nouveaux comptes ; `gemini-3.5-flash` renvoyait des 503 « high demand » (≈ 60 à 220 s par appel avec les nouvelles tentatives). Le « lite » répond en ≈ 1 s. Modifiable dans `.env`. | Choix du modèle |
| C2 | Soumission de l'agent | 5ᵉ outil technique `proposer_configuration(ids, justification)` : il déclenche le nœud `verifier` (code). Ce n'est pas un outil métier ; les 4 outils du cahier des charges sont inchangés. | Ajout |
| C3 | Graphe | `planifier → agent ⇄ outils → verifier → (agent | repondre)`. Une itération = un passage dans `verifier` (MAX_ITER = 5). Garde-fou supplémentaire : 30 appels au nœud agent au maximum. | Non |
| C4 | Garde-fou de sortie | Dans `repondre`, le LLM rédige la réponse, mais le code impose `ids` = configuration vérifiée (ou `[]` en cas d'échec). Toute divergence est tracée (`correction_garde_fou`). Le total annoncé reste celui du LLM (il est donc évalué). | Non |
| C5 | Refus par l'agent | L'agent peut refuser avant MAX_ITER (`proposer_configuration([])`). Ce refus n'est pas vérifiable par le code sans oracle : un refus à tort est compté comme « faux refus » dans l'évaluation. | Non |
| C6 | AI Agent | Même graphe sans `search_products` ni `optimize_configuration`. **Observation** : il ne se contente pas d'erreurs « id inconnu » (hypothèse de context.md) ; il devine des ids au format `CPU-001` et **sonde le catalogue via `check_compatibility` / `calculate_total`**, qui lui renvoient attributs et prix. Les outils de vérification servent alors de canal de retrieval détourné, coûteux en appels. | Résultat ≠ hypothèse |
| C7 | LLM seul | Avec la consigne « n'invente jamais de produit », `gemini-3.5-flash-lite` refuse souvent faute de catalogue (faux refus), au lieu d'halluciner (ce que faisait `gemini-3.5-flash`). Consigne non retouchée pour ne pas biaiser la comparaison. | Observation |
| C8 | Naive RAG | Prix et stock ajoutés au contexte **depuis le JSON** (pas depuis l'index). **v1** : top-12 global, qui ne couvrait pas les 7 catégories (0 % de succès sur les requêtes faisables). **v2 (demande du binôme)** : 7 recherches FAISS filtrées par catégorie, k = 3 chacune (21 fiches), puis un seul appel LLM, toujours sans vérification. | Écart à demarche.md (k ≈ 10-14 global) |
| C9 | Besoins de l'Agentic RAG | Extraits par le LLM (nœud `planifier`) ; l'évaluation, elle, vérifie toujours avec les besoins de référence de `test_queries.json`. | Non |

## Phase D — Évaluation

| # | Sujet | Décision |
|---|---|---|
| D1 | Cache | Deux niveaux : `results/runs/*.json` (exécution complète, latence d'origine) et `llm_cache/rep<r>.sqlite` (une base par répétition pour garder les répétitions indépendantes). Les exécutions en erreur technique ne sont pas mises en cache. |
| D2 | Succès | Requête faisable : configuration réellement valide (0 violation, contraintes comprises). Infaisable : refus (ids vides, `configuration_valide_annoncee = false`). |
| D3 | Fidélité | % des pièces proposées citées dans `sources_ids` et existantes ; pour un refus, % des sources citées qui existent. |
| D4 | `--dry-run` | S04 et S06, une répétition, fichiers suffixés `_dry_run`. |
| D5 | Latence | Inclut les nouvelles tentatives de la bibliothèque Gemini en cas de 503 : elle dépend de la charge du fournisseur. |

## Phase E — Interface

| # | Sujet | Décision |
|---|---|---|
| E1 | Mode rejeu | Lit `demo_cache/<requete>_<systeme>.json` (copie de la 1ʳᵉ répétition de l'évaluation) ; aucun appel réseau ni clé requise. |
| E2 | Règles affichées | Recalculées par `check_rules` dans l'interface, indépendamment de ce qu'affirme le système. |
| E3 | Test | `tests/test_app.py` exécute l'application avec `streamlit.testing` en mode rejeu. |
| D6 | Latence | La synthèse affiche la **médiane** par répétition et le **maximum**. **Seuil `LATENCE_MAX_S = 600` s (`src/config.py`)** : au-delà, l'exécution est une anomalie technique (nouvelles tentatives du fournisseur pendant un quota épuisé, mise en veille…). Elle est comptée comme erreur technique, exclue des critères et **non mise en cache** (elle sera refaite). Cas rencontré : `ai_agent_S10_rep2` (15 460 s), supprimé du cache. |
| D7 | Incohérence S03 (jeu d'origine) | `stockage_min_go = 1000` alors que le texte de S03 (« PC gaming 4K, budget 6000 TND, 32 Go RAM ») ne mentionne pas de stockage. Un système qui suit le texte peut violer `B_STOCKAGE`. **Corrigé à la demande du binôme** : texte devenu « PC gaming 4K, budget 6000 TND, 32 Go RAM et 1 To de stockage » ; aucun autre champ modifié. |
| D8 | Quota Gemini | Palier gratuit : **500 requêtes / jour / modèle** pour `gemini-3.5-flash-lite`. L'évaluation complète demande ≈ 1 200 appels : elle s'étale sur plusieurs jours (le cache permet de reprendre là où l'on s'est arrêté) ou nécessite un palier payant. `--cache-seul` produit la synthèse sans aucun appel. |
| D9 | Erreurs techniques | Exclues des critères (elles mesurent le fournisseur, pas l'architecture) et comptées dans la colonne « Erreurs techniques (exclues) » ; le nombre d'exécutions abouties est indiqué en tête de la synthèse. |
| D10 | Succès séparé | « Succès global » remplacé par deux colonnes : **succès sur les requêtes faisables** (configuration réellement valide) et **refus correct sur les requêtes infaisables**. Un système qui refuse tout ne peut plus paraître correct. |
| D11 | Invalidation ciblée du cache | Après les corrections C8 et D7 : suppression de toutes les exécutions `naive_rag` et de toutes les exécutions de S03 (31 fichiers de `results/runs/`, plus leurs 16 copies dans `demo_cache/`). Le reste du cache est conservé (61 exécutions). `llm_cache/` n'a pas été touché : les prompts modifiés ne correspondent plus à aucune entrée. |
| D12 | Métriques sur configurations proposées | Exactitude des ids, prix exacts, respect des contraintes, violations / config, fidélité aux sources et écart à l'optimum sont calculés **uniquement sur les exécutions qui proposent une configuration** (ids non vides **et** `configuration_valide_annoncee = true`) ; « — » s'il n'y en a aucune. Nouvelle colonne « Configurations proposées (n) ». Cas corrigé : une sortie du LLM seul (S12, rép. 1) renvoyait des ids sans les annoncer valides ; elle était comptée et affichait 100 % d'exactitude et de respect des contraintes. « Respect contraintes » porte sur toutes les propositions, y compris sur les requêtes infaisables (une proposition y viole forcément une contrainte). |

## Phase F — Vérification finale

| # | Vérification | Résultat |
|---|---|---|
| F1 | Environnement virtuel vierge (`.venv_clean`, Python 3.12.3) + `pip install -r requirements.txt` | OK, `pip check` sans conflit |
| F2 | `pytest` dans l'environnement vierge | 50 tests réussis |
| F3 | `validate_catalog`, `oracle`, `eval --dry-run` (servi par le cache) | OK |
| F4 | `streamlit run app.py` (serveur headless, `/_stcore/health`) | OK ; mode rejeu testé par `tests/test_app.py` |
| F5 | Mode direct | Validé par la CLI sur le vrai LLM (même fonction `executer`) ; à revérifier dans l'interface après remise à zéro du quota |
| F6 | Évaluation complète | **Incomplète : 92/156 exécutions** (quota journalier). À relancer avec `python -m scripts.eval` |

## Modification de context.md

À la demande du binôme, une note a été ajoutée dans `context.md`, section 7 : l'AI Agent sonde le catalogue via les identifiants prévisibles. C'est un résultat observé, pas une hypothèse.
