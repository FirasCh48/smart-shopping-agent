# Mini-projet pédagogique — Smart Shopping Agent

## 1. Cas d'étude
Assistant d'achat qui assemble un **PC gaming** à partir d'un **catalogue fictif**, sous contraintes de **budget** et d'**exigences techniques** (ex. « PC pour jouer en 1440p, budget 3 500 TND, boîtier compact »).

Pourquoi ce cas illustre bien le sujet :
- Un LLM seul invente des produits, des prix et des stocks (hallucination, données privées absentes).
- Un Naive RAG retrouve des fiches pertinentes mais ne vérifie ni la compatibilité ni le budget total.
- Un agent sans retrieval sait calculer et vérifier, mais ne connaît pas le catalogue.
- L'Agentic RAG combine recherche dans le catalogue + outils de vérification + boucle de correction.

## 2. Catalogue fictif (à générer)
- 40 à 60 produits, 7 catégories : CPU, carte mère, RAM, GPU, stockage, alimentation (PSU), boîtier.
- Format : `catalog.json` (ou CSV) + une fiche texte descriptive par produit (pour l'indexation RAG).
- Champs : `id`, `categorie`, `marque` (fictive ou générique), `modele`, `prix_tnd`, `stock`, `description`, et attributs techniques :
  - CPU : `socket`, `tdp_w`, `cœurs`
  - Carte mère : `socket`, `type_ram`, `format` (ATX / mATX / ITX)
  - RAM : `type_ram`, `capacite_go`
  - GPU : `tdp_w`, `longueur_mm`, `vram_go`, `niveau` (1080p / 1440p / 4K)
  - PSU : `puissance_w`
  - Boîtier : `formats_acceptes`, `longueur_gpu_max_mm`
- Inclure volontairement des pièges : produits en rupture de stock, paires incompatibles proches sémantiquement, produit « idéal » hors budget.

## 3. Règles de compatibilité (heuristiques pédagogiques — à signaler comme telles)
1. `cpu.socket == carte_mere.socket`
2. `ram.type_ram == carte_mere.type_ram`
3. `carte_mere.format ∈ boitier.formats_acceptes`
4. `gpu.longueur_mm ≤ boitier.longueur_gpu_max_mm`
5. `psu.puissance_w ≥ marge × (cpu.tdp_w + gpu.tdp_w + forfait_autres)` — marge et forfait fixés dans le code et affichés
6. `stock > 0` pour chaque produit ; `total ≤ budget`

## 4. Stack technique
Python · Streamlit (interface) · LangChain (chargement, embeddings, retriever) · LangGraph (graphe d'agent avec boucle) · FAISS (index vectoriel local) · modèle d'embedding Sentence Transformers · un LLM supportant le tool calling (API ou local).
Épingler les versions dans `requirements.txt` ; vérifier les API dans la documentation officielle.

## 5. Exemple Python 1 — Naive RAG
Fiches produits → chunking → embeddings → index FAISS → top-k → prompt augmenté → réponse.
Objectif pédagogique : montrer le gain sur le LLM seul (produits réels du catalogue, prix exacts) **et** ses limites (aucune vérification de compatibilité ni du total).

## 6. Exemple Python 2 — Agentic RAG avec Tool Calling
Outils exposés au LLM :
| Outil | Entrée | Sortie |
|---|---|---|
| `search_products(query, categorie, prix_max)` | requête + filtres | top-k produits (retrieval FAISS + filtre métadonnées) |
| `check_compatibility(configuration)` | liste d'id | liste des règles violées (vide si OK) |
| `calculate_total(configuration)` | liste d'id | total TND, écart au budget |
| `optimize_configuration(configuration, budget)` | configuration + budget | proposition de remplacement de la pièce la plus coûteuse non essentielle |

Boucle agentique (LangGraph) : planifier les catégories → rechercher → sélectionner → vérifier compatibilité → calculer total → si échec : corriger et recommencer → répondre avec la configuration, le total et les sources (id des fiches).
**Conditions d'arrêt** : configuration valide, ou nombre maximal d'itérations atteint (ex. 5) → réponse honnête « aucune configuration valide trouvée ».

## 7. Démonstration comparative
Même jeu de requêtes de test (8 à 10, dont des pièges) sur 4 systèmes : LLM seul · Naive RAG · AI Agent (outils sans retrieval) · Agentic RAG.

## 8. Évaluation
| Critère | Mesure |
|---|---|
| Exactitude | produits et prix existent bien dans le catalogue |
| Respect des contraintes | total ≤ budget, besoins respectés |
| Compatibilité | nombre de règles violées (0 attendu) |
| Fidélité aux sources | chaque affirmation rattachée à une fiche (id) |
| Latence | temps moyen par requête |
| Coût | nombre d'appels LLM / tokens par requête |

Présenter les résultats dans un tableau 4 systèmes × 6 critères, puis justifier la valeur ajoutée de l'Agentic RAG **et** son coût (plus lent, plus d'appels).

## 9. Livrables du mini-projet
`catalog.json` · `naive_rag.py` · `agentic_rag.py` · `tools.py` · `app.py` (Streamlit) · `eval.py` · `requirements.txt` · `README.md` · captures d'écran pour les slides.
