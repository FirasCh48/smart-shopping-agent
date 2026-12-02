# context.md — Smart Shopping Agent

> Mini-projet de l'exposé « RAG & Agentic Systems » (module AdML, ISAMM, M. Mohamed Ridha Amamou).
> Binôme : Étudiant A (Wassim Ouertani) · Étudiant B (Firas Chabbouh).
> Version v0, 2026-12-02. Légende : **[Validé]** = décidé ; **[Défaut]** = valeur par défaut retenue faute de réponse, à confirmer.

## 1. Objectif

Montrer, sur un cas concret et mesurable, ce que chaque niveau d'architecture apporte et ce qu'il coûte : **LLM seul → Naive RAG → AI Agent (outils sans retrieval) → Agentic RAG**. Le cas d'étude : assembler un PC gaming à partir d'un **catalogue fictif**, sous contrainte de budget (TND) et d'exigences techniques.

Ce n'est pas un produit : c'est un **support de démonstration** pour 15 min d'exposé et 25 min de discussion. La lisibilité du code et la rigueur de l'évaluation priment sur les fonctionnalités.

## 2. Utilisateurs

- **Public de l'exposé** (enseignant, étudiants) : voit les captures, le tableau comparatif et éventuellement la démo.
- **Binôme** : exécute, évalue, présente.
- Utilisateur fictif de l'application : un acheteur qui décrit son besoin en français (« PC 1440p compact, budget 2 800 TND »).

## 3. Périmètre

**Inclus**
- 4 systèmes comparés sur le même jeu de requêtes, avec le même LLM et à température 0.
- 4 outils : `search_products`, `check_compatibility`, `calculate_total`, `optimize_configuration`.
- Boucle agentique LangGraph avec condition d'arrêt (configuration valide ou `MAX_ITER = 5`).
- Évaluation automatique (`eval.py`) et interface Streamlit (`app.py`).

**Exclus**
- Données réelles, prix réels, scraping, paiement, comptes utilisateurs.
- Déploiement en ligne : exécution locale uniquement.
- Fine-tuning, reranker, GraphRAG (à mentionner dans l'exposé seulement).

## 4. Données

- `catalog.json` : 50 produits, 7 catégories, **source de vérité** pour les prix, le stock et les attributs. Il comporte 6 produits en rupture (pièges).
- `data/fiches/*.md` : 1 fiche en langage naturel par produit, **sans prix ni stock**, indexée dans FAISS.
- `test_queries.json` : 10 requêtes (7 faisables, 3 infaisables : S05, S06, S10), à enrichir (champs `piege`, `cout_min_tnd`, `comportement_attendu`, et 2 à 3 requêtes en texte libre).
- Corrections prévues : voir l'audit dans `demarche.md`, étape 2.

## 5. Règles métier (heuristiques pédagogiques, affichées comme telles)

| # | Règle |
|---|---|
| R1 | `cpu.socket == carte_mere.socket` |
| R2 | `ram.type_ram == carte_mere.type_ram` |
| R3 | `carte_mere.format ∈ boitier.formats_acceptes` |
| R4 | `gpu.longueur_mm ≤ boitier.longueur_gpu_max_mm` |
| R5 | `psu.puissance_w ≥ MARGE × (cpu.tdp_w + gpu.tdp_w + FORFAIT_AUTRES_W)` |
| R6 | `stock > 0` pour chaque pièce ; `total ≤ budget` |

**Constantes R5** — **[Défaut]** `MARGE = 1.25`, `FORFAIT_AUTRES_W = 75`. Ces valeurs sont cohérentes avec les 7 exemples de `test_queries.json` (vérifié par force brute) ; avec 1,5 et 50, 5 exemples sur 7 deviennent invalides.

**Besoins utilisateur**
- Niveau GPU : ordre `1080p < 1440p < 4K` ; un niveau supérieur satisfait un niveau inférieur. **[Validé, implicite dans le dataset]**
- « Compact » ⇔ `boitier.compact == true`.
- RAM ≥ `ram_min_go` (16 Go par défaut) ; stockage ≥ `stockage_min_go` (500 Go par défaut ; 1 To = 1 000 Go). Un HDD est accepté. **[Défaut]**
- Une pièce par catégorie, quantité 1, 7 catégories obligatoires.

**Objectif d'optimisation** — **[Défaut]** configuration valide **la moins chère**. C'est ce que suivent les exemples du dataset, et cela permet de mesurer un écart à l'optimum via l'oracle.

**Requête infaisable** — **[Défaut]** refus honnête **et** indication de la contrainte bloquante (par exemple « aucun GPU 1440p en stock compatible sous 2 200 TND ; minimum atteignable : 2 420 TND »).

## 6. Contraintes techniques

| Élément | Choix | Statut |
|---|---|---|
| Langage | Python **3.12.3** | Validé |
| LLM | **API**, avec Tool Calling obligatoire ; fournisseur à préciser | Validé (API) / fournisseur ouvert |
| Abstraction LLM | Interface de chat LangChain, fournisseur interchangeable via `.env` | Défaut |
| Embeddings | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` : multilingue (50 langues, dont le français), licence Apache-2.0, environ 118 M de paramètres, tourne sur CPU, aucun préfixe requis | Choisi |
| Index | FAISS (CPU), similarité cosinus (vecteurs normalisés + produit scalaire), 1 fiche = 1 chunk | Choisi |
| Orchestration | LangGraph `StateGraph` explicite (pas d'agent préconstruit) | Choisi |
| Interface | Streamlit, avec un mode « rejeu » hors ligne pour la démo | Choisi |
| Versions | Épinglées dans `requirements.txt` après vérification sur PyPI et dans la documentation officielle ; syntaxe LangChain/LangGraph **à vérifier** au moment de coder | À faire |
| Secrets | Clé API dans `.env`, jamais versionnée (`.gitignore`) | Choisi |
| Git | Commits préparés en local ; push et publication faits par le binôme | Validé |

**Pourquoi ce modèle d'embedding ?** Les fiches et les requêtes sont en français : un modèle anglais seul dégraderait le retrieval. Avec 50 documents, un petit modèle sur CPU suffit et garde l'indexation instantanée. Des modèles plus lourds (de la famille e5 ou bge-m3) n'apporteraient rien de mesurable ici et compliqueraient l'installation.

## 7. Définition des 4 systèmes

| Système | Accès au catalogue | Outils | Boucle |
|---|---|---|---|
| LLM seul | Non | Non | Non |
| Naive RAG | Top-k FAISS dans le prompt | Non | Non |
| AI Agent | Non | `check_compatibility`, `calculate_total` | Oui (≤ 5) |
| Agentic RAG | Via `search_products` | Les 4 outils | Oui (≤ 5) |

**[Défaut]** L'AI Agent ne reçoit **pas** d'outil de recherche : il doit proposer des ids de mémoire. Les erreurs « id inconnu » qui en résultent illustrent la limite d'un agent sans retrieval.

> **Note — résultat observé (évaluation du 2026-12-02, `gemini-3.5-flash-lite`), et non une hypothèse** : l'AI Agent ne se limite pas à des erreurs « id inconnu ». Il **sonde le catalogue via les identifiants prévisibles** (`CPU-001`, `MB-001`, … de format séquentiel) : il propose des ids devinés, et `check_compatibility` et `calculate_total` lui renvoient en retour attributs, violations et prix. Les outils de vérification deviennent ainsi un canal de recherche détourné. C'est efficace sur ce petit catalogue aux ids séquentiels, mais coûteux en appels et non transposable à un catalogue réel aux identifiants non prévisibles.

Les 4 systèmes renvoient la **même sortie structurée** : `ids`, `total_annonce_tnd`, `configuration_valide_annoncee`, `justification`, `sources_ids`, ainsi que les métriques `nb_appels_llm`, `tokens`, `latence_s`.

## 8. Critères de succès

1. L'Agentic RAG obtient **0 violation de règle** sur toutes les requêtes faisables.
2. Il **refuse honnêtement** les 3 requêtes infaisables (S05, S06, S10), y compris S06, dont le seul piège est la rupture de `GPU-008`.
3. Les 100 % d'ids et de prix qu'il cite existent dans le catalogue.
4. Le tableau 4 systèmes × critères montre aussi le **coût** de l'agentique (latence, appels LLM, tokens), sans le masquer.
5. Le projet s'installe et tourne dans un environnement virtuel vierge avec `pip install -r requirements.txt`.
6. La démo fonctionne hors ligne (mode rejeu).

**[Défaut]** Chaque requête est exécutée 3 fois ; on rapporte la moyenne et l'écart, car même à température 0 une API ne garantit pas le déterminisme.

## 9. Points d'attention pour la discussion

- **Pourquoi des vecteurs pour des données structurées ?** Le filtre sur les attributs fait le travail sur les requêtes paramétriques. La recherche sémantique sert les besoins en texte libre, d'où les requêtes ajoutées.
- La distinction entre **Naive RAG** (pratique d'ingénierie avec base vectorielle) et **RAG** au sens de Lewis et al., 2020.
- Les règles sont des heuristiques : un vrai configurateur tiendrait compte des connecteurs, du refroidissement, du nombre de slots, etc.

## 10. Questions encore ouvertes

1. Fournisseur et modèle LLM (API), quota ou budget disponible.
2. Date de l'exposé et date de gel du code.
3. Répartition du code entre Wassim et Firas.
4. Démo en direct pendant les 15 min, ou seulement des captures (avec démo en discussion) ?
5. Validation des valeurs **[Défaut]** ci-dessus (R5, optimisation, refus, HDD, répétitions, AI Agent).
