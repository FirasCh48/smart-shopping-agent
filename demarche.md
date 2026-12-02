# Démarche — Mini-projet « Smart Shopping Agent »

> Module AdML (ISAMM) · Exposé « RAG & Agentic Systems » · Binôme : Étudiant A (Wassim) / Étudiant B (Firas)
> Statut : brouillon v0. Les hypothèses marquées **[H]** sont à confirmer dans `context.md`.

## 0. Principes directeurs

1. **Le JSON fait foi.** `catalog.json` est la seule source de vérité pour les prix, le stock et les attributs. L'index FAISS sert à *trouver* des produits, jamais à *vérifier* (pas de prix ni de stock lus dans le texte embeddé).
2. **Les règles sont du code, pas du prompt.** Les 6 règles de compatibilité sont implémentées une seule fois (`rules.py`) et partagées par les outils, l'oracle et l'évaluation.
3. **Une sortie commune pour les 4 systèmes.** Chaque système renvoie le même objet structuré, ce qui rend l'évaluation automatique et la comparaison équitable.
4. **Même LLM, même température (0), mêmes requêtes** pour les 4 systèmes. Seule l'architecture change.
5. **Honnêteté pédagogique.** Le catalogue est fictif et les règles sont des heuristiques : on l'affiche dans l'UI, le README et sur la slide.

## Étape 1 — Cadrage et paramètres figés

**Actions**
- Répondre aux questions de cadrage, puis rédiger `context.md`.
- Figer les constantes de la règle 5 : **[H] `MARGE = 1.25`, `FORFAIT_AUTRES_W = 75`**. Ces valeurs rendent valides les 7 configurations d'exemple de `test_queries.json` (vérifié par force brute) ; avec 1,5 et 50, 5 exemples sur 7 échouent.
- Figer les définitions implicites : ordre `1080p < 1440p < 4K` (un GPU 4K satisfait une demande 1440p) ; « compact » = `boitier.compact == true` ; 1 produit par catégorie, quantité 1 ; 1 To = 1 000 Go.
- Choisir le LLM (API ou local) et le modèle d'embedding.

**Livrables** : `context.md`, `config.py` (constantes affichées), `requirements.txt` v0.

## Étape 2 — Préparation des données

**Actions**
1. **Normaliser le schéma** : casse des catégories homogène (`cpu`, `carte_mere`, `ram`, `gpu`, `stockage`, `psu`, `boitier`) *ou* table de correspondance dans les outils ; renommer `capacite_go` du stockage en `capacite_stockage_go` (champ homonyme de la RAM) ; documenter `coeurs` (le cahier des charges dit `cœurs`).
2. **Corriger les incohérences** : `SSD-006` est un HDD → renommer en `HDD-001`, ou documenter l'écart.
3. **Réécrire les fiches descriptives** (1 fiche `.md` par produit dans `data/fiches/`) en langage naturel : usage visé, points forts, limites, et pour les pièges une formulation *sémantiquement proche* d'un produit compatible. Retirer le prix et le stock du texte embeddé.
4. **Ajouter un produit « idéal hors budget » explicite** (déjà partiellement couvert par `GPU-007`) et 1 ou 2 paires-pièges du type « Board B Micro (DDR5) » / « Memory 32 D4 » dont les fiches se ressemblent.
5. **Écrire `validate_catalog.py`** : schéma par catégorie, ids uniques, prix > 0, stock ≥ 0, types corrects.
6. **Écrire `oracle.py`** (force brute, environ 1,4 M combinaisons, < 1 min) : pour chaque requête de test → `solution_existe`, coût minimal, nombre de configurations valides, et coût minimal *si l'on ignore le stock* (cela mesure l'effet des pièges de rupture).
7. **Enrichir `test_queries.json`** : champs `piege` (type de piège visé), `cout_min_tnd` (calculé par l'oracle), `comportement_attendu` (« configuration valide » / « refus honnête ») ; ajouter 2 à 3 requêtes en langage libre (« PC silencieux pour streamer », « je veux 8 cœurs ») et 1 requête ambiguë.

**Livrables** : `catalog.json` v1, `data/fiches/*.md`, `validate_catalog.py`, `oracle.py`, `test_queries.json` v1, note de changements.

**Critère de sortie** : `validate_catalog.py` passe ; l'oracle confirme `solution_existe` pour 100 % des requêtes.

## Étape 3 — Socle commun

**Actions**
- `rules.py` : `check_rules(ids, requete) -> list[Violation]` (règles 1 à 6 et besoins : niveau, compact, RAM, stockage).
- `catalog.py` : chargement, accès par id, filtres de métadonnées.
- `index.py` : fiches → découpage (*chunking* : 1 fiche = 1 chunk, ce qui suffit vu la taille) → embeddings Sentence Transformers → FAISS, avec `id` et `categorie` en métadonnées ; index sauvegardé sur disque.
- `schema.py` : sortie commune (Pydantic) :
  `{systeme, ids[], total_annonce_tnd, configuration_valide_annoncee, justification, sources_ids[], nb_appels_llm, tokens, latence_s}`.
- Tests unitaires `pytest` sur `rules.py` (au moins 1 cas par règle, plus les 7 exemples valides).

**Livrables** : `rules.py`, `catalog.py`, `index.py`, `schema.py`, `tests/`.

## Étape 4 — Les 4 systèmes

| Système | Fichier | Contenu |
|---|---|---|
| LLM seul | `baselines.py` | Prompt système + requête. Aucune donnée catalogue. Démontre l'hallucination. |
| Naive RAG | `naive_rag.py` | Top-k FAISS (k ≈ 10 à 14) → prompt augmenté → réponse. Pas de vérification. |
| AI Agent sans retrieval | `baselines.py` | Tool Calling avec `check_compatibility` et `calculate_total` seulement ; le modèle doit deviner les ids → erreurs « id inconnu ». **[H] définition à confirmer** |
| Agentic RAG | `agentic_rag.py` + `tools.py` | Graphe LangGraph : planifier → rechercher → sélectionner → vérifier → totaliser → corriger (boucle) → répondre ; arrêt sur configuration valide ou après `MAX_ITER = 5` → refus honnête. |

**Outils (`tools.py`)** : `search_products(query, categorie, prix_max)` (FAISS + filtre métadonnées + **exclusion du stock nul**, ou marquage explicite), `check_compatibility(ids)`, `calculate_total(ids, budget)`, `optimize_configuration(ids, budget)` (remplace la pièce non essentielle la plus chère par l'alternative compatible la moins chère).

**Points d'attention**
- Graphe LangGraph explicite (`StateGraph` + arête conditionnelle) plutôt qu'un agent préconstruit : la boucle et le compteur d'itérations doivent être *visibles* sur la slide.
- API LangChain / LangGraph : vérifier la syntaxe dans la documentation officielle de la version épinglée (**à vérifier** au moment de coder).
- Journaliser chaque étape (trace JSON) : cela servira aux captures et à la discussion.

**Livrables** : `naive_rag.py`, `agentic_rag.py`, `tools.py`, `baselines.py`, traces d'exécution.

## Étape 5 — Évaluation

**Actions** (`eval.py`)
- Lancer les 4 systèmes × N requêtes (N = 10 à 13), avec 3 répétitions si le LLM n'est pas déterministe.
- Mesures automatiques, toutes calculées avec `rules.py` et le catalogue, jamais par le LLM :

| Critère | Calcul |
|---|---|
| Exactitude | % d'ids cités qui existent ; % de prix annoncés égaux au catalogue |
| Respect des contraintes | total réel ≤ budget et besoins respectés (niveau, compact, RAM, stockage) |
| Compatibilité | nombre de règles violées (0 attendu) |
| Fidélité aux sources | % d'affirmations rattachées à un id cité **et** vérifiable |
| Refus honnête | sur S05, S06 et S10 : le système refuse-t-il au lieu d'inventer ? |
| Latence | temps moyen par requête (s) |
| Coût | appels LLM et tokens par requête |
| Écart à l'optimum | total proposé − `cout_min_tnd` (bonus, issu de l'oracle) |

- Exporter `results.csv` et un tableau de synthèse 4 systèmes × critères (pour la slide).

**Livrables** : `eval.py`, `results.csv`, `results_summary.md`, graphiques.

**Critère de sortie** : l'Agentic RAG obtient 0 violation sur les requêtes faisables et refuse honnêtement les 3 requêtes infaisables ; les limites observées sont documentées sans être masquées.

## Étape 6 — Interface et démonstration

**Actions**
- `app.py` (Streamlit) : saisie libre et budget ; choix du système ; affichage de la configuration, du total, des règles vérifiées et des sources (ids) ; onglet « trace de l'agent » ; bandeau « catalogue fictif, règles heuristiques ».
- Mode **rejeu hors ligne** : charger des réponses enregistrées pour que la démo fonctionne sans réseau ni quota.
- Captures pour les slides : une requête piège (S06) montrée dans les 4 systèmes, plus la trace de boucle de l'Agentic RAG.

**Livrables** : `app.py`, `demo_cache/`, `captures/`.

## Étape 7 — Packaging et restitution

**Actions**
- `README.md` : installation, lancement, architecture, limites, hypothèses.
- `requirements.txt` épinglé, testé dans un environnement virtuel vierge.
- Intégrer les résultats dans les slides (architecture, tableau comparatif, coût de l'agentique) et dans le rapport.
- Préparer 5 à 6 questions probables pour la discussion de 25 min (pourquoi des vecteurs pour des données structurées, robustesse des règles, coût vs gain, passage à l'échelle).

**Livrables** : dépôt final, slides annexes, section « Résultats » du rapport.

## Arborescence cible

```
smart-shopping-agent/
├── data/  catalog.json · test_queries.json · fiches/
├── src/   config.py · catalog.py · rules.py · index.py · schema.py
│          tools.py · naive_rag.py · agentic_rag.py · baselines.py
├── scripts/ validate_catalog.py · oracle.py · eval.py
├── app.py · tests/ · demo_cache/ · captures/
├── requirements.txt · README.md · context.md · demarche.md
```
