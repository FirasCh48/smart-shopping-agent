# Démarche de réalisation et vérification — Smart Shopping Agent

Ce document retrace ce qui a été fait, étape par étape, et la vérification complète du projet faite le **2026-12-08** dans le navigateur et en ligne de commande. Toutes les captures sont dans [docs/captures/](docs/captures/).

**Verdict : tout fonctionne.**

| Vérification | Résultat |
|---|---|
| Tests automatiques | 56 sur 56 |
| Catalogue | 50 produits valides |
| Oracle | identique aux valeurs de référence |
| Évaluation | 156 exécutions sur 156 |
| Interface en mode rejeu | 10 écrans sur 10 |
| Interface en mode Direct (appels réels à Gemini) | 3 écrans sur 3 |
| Erreurs Python ou JavaScript | 0 |

Deux petits défauts d'affichage ont été trouvés pendant le test et corrigés (voir §4).

---

## 1. Ce qui a été fait, phase par phase

Chaque phase a donné lieu à un commit local, avec un message en français.

### Phase A — Données
1. **Catalogue validé** (`scripts/validate_catalog.py`) :
   - schéma par catégorie, ids uniques, prix et stock valides ;
   - 50 produits, dont 6 en rupture.
2. **50 fiches produit en français** (`data/fiches/*.md`) :
   - elles décrivent l'usage, les points forts et les limites ;
   - elles ne contiennent **jamais** de prix ni de stock : `catalog.json` reste la seule source de vérité.
3. **Oracle par force brute** (`scripts/oracle.py`) :
   - il parcourt les 870 912 combinaisons et réutilise les règles de `src/rules.py` ;
   - il retrouve exactement les valeurs de référence : S01 1790, S02 2450, S03 3650, S04 2420, S07 3720, S08 1890 et S09 2450 TND ;
   - S05, S06 et S10 sont infaisables ;
   - S06 deviendrait faisable à 2015 TND si l'on ignorait le stock.
4. **Jeu de requêtes enrichi** (`data/test_queries.json`) :
   - champs ajoutés : piège, coût minimal, comportement attendu ;
   - 3 requêtes ajoutées : S11 et S12 en texte libre, S13 avec le produit « idéal » hors budget.

### Phase B — Socle commun
- `src/config.py` : constantes (`MARGE = 1.25`, `FORFAIT_AUTRES_W = 75`, `MAX_ITER = 5`).
- `src/rules.py` : règles R1 à R6 et besoins utilisateur, écrits **une seule fois** et réutilisés partout ; aucune vérification n'est confiée au LLM.
- `src/index.py` : embeddings multilingues normalisés et index FAISS (produit scalaire, soit une similarité cosinus).
- `src/schema.py` : une sortie Pydantic commune aux 4 systèmes.
- `src/llm.py` : fabrique du LLM, compteur d'appels et de tokens, cache SQLite.

### Phase C — Les 4 systèmes
| Système | Fonctionnement |
|---|---|
| LLM seul | un appel, sans catalogue |
| Naive RAG | 7 recherches FAISS (une par catégorie, k = 3), un appel, aucune vérification |
| AI Agent | graphe LangGraph avec outils de vérification, sans recherche |
| Agentic RAG | `StateGraph` explicite : planifier → agent ⇄ outils → vérifier → répondre, avec boucle de correction (5 itérations au plus) et garde-fou de sortie |

### Phase D — Évaluation
- `scripts/eval.py` : 4 systèmes × 13 requêtes × 3 répétitions, soit 156 exécutions.
- Tous les critères sont calculés par le code. Le succès est mesuré **séparément** sur les requêtes faisables et infaisables.
- Les exécutions sont mises en cache, pour ne jamais payer deux fois le même appel.

### Phase E — Interface
- `app.py` (Streamlit) :
  - mode **rejeu hors ligne**, sans clé ni réseau, et mode **Direct** ;
  - comparaison des 4 systèmes côte à côte ;
  - onglets Configuration, Règles vérifiées et Trace.

### Phase F — Finition
- README, `NOTES_IMPLEMENTATION.md` (écarts et hypothèses) et `ETAT_DU_PROJET.md`.
- Installation vérifiée dans un environnement virtuel vierge.

### Évaluation complète (du 2026-12-02 au 2026-12-04)
- Elle a été étalée sur 3 jours à cause du quota gratuit de Gemini (500 requêtes par jour) et de coupures réseau.
- Les exécutions en erreur n'ont jamais été mises en cache. Elles ont été relancées jusqu'à obtenir **156 exécutions sur 156**.

---

## 2. Vérification en ligne de commande (2026-12-08)

### Tests automatiques : 56 sur 56
Ils couvrent les règles, les données et l'oracle, les outils, l'agent hors ligne, le Naive RAG, les mesures de l'évaluation et l'interface.

![Tests](docs/captures/30_terminal_tests.png)

### Validation du catalogue
![Catalogue](docs/captures/31_terminal_validation_catalogue.png)

### Oracle : coût minimal de chaque requête
Les valeurs sont identiques aux références de l'énoncé.

![Oracle](docs/captures/32_terminal_oracle.png)

### Synthèse de l'évaluation (156 sur 156, sans appel LLM)
La synthèse régénérée depuis le cache est identique, à l'octet près, à celle qui est commitée.

![Évaluation](docs/captures/33_terminal_evaluation_synthese.png)

### Appel réel en ligne de commande : Agentic RAG
L'Agentic RAG renvoie une configuration à 2 720 TND pour un budget de 2 800, avec 0 violation vérifiée par le code.

![CLI](docs/captures/34_terminal_cli_agentic_rag.png)

---

## 3. Vérification de l'interface dans le navigateur

### Méthode
- Microsoft Edge est piloté par Playwright.
- Chaque écran est contrôlé automatiquement : aucune exception Streamlit, aucun message d'erreur, aucune erreur dans la console du navigateur.

### Mode rejeu hors ligne

**Écran d'accueil.** Il affiche :
- le bandeau « catalogue fictif, règles heuristiques » ;
- dans la barre latérale, les paramètres (MARGE, forfait, MAX_ITER, modèle, embeddings).

![Accueil](docs/captures/10_accueil_rejeu_comparer_4.png)

**S06, le piège de la rupture de stock.** La seule solution à 2015 TND utilise `GPU-008`, qui est en rupture. Les 4 systèmes refusent ; l'Agentic RAG nomme la contrainte bloquante (le budget).

![S06](docs/captures/11_S06_comparer_4_piege_rupture.png)

**S04, Agentic RAG.**
- Configuration valide.
- Règles vérifiées par le code : tout est vert.
- La trace montre le plan, les appels `search_products`, puis `check_compatibility` et `calculate_total`, la vérification (itération 1, valide) et la réponse.

![S04 configuration](docs/captures/12_S04_agentic_rag_configuration.png)
![S04 règles](docs/captures/13_S04_agentic_rag_regles_verifiees.png)
![S04 trace](docs/captures/14_S04_agentic_rag_trace.png)

**S13, la limite du Naive RAG.**
- Il annonce 3 960 TND, mais le total réel du catalogue est de 4 730 TND (⚠️ écart).
- Sans vérification, il dépasse le budget de 730 TND (❌ R6).

![S13 configuration](docs/captures/15_S13_naive_rag_total_faux.png)
![S13 règles](docs/captures/16_S13_naive_rag_regles_violees.png)

**S04, AI Agent.** La trace montre comment il « sonde » le catalogue avec les seuls outils de vérification (`check_compatibility` et `calculate_total`). Il lui faut 3 itérations de vérification avant d'obtenir une configuration valide.

![AI Agent trace](docs/captures/17_S04_ai_agent_trace.png)

**S07, une limite visible.** Dans cette répétition, l'AI Agent et l'Agentic RAG refusent à tort une requête pourtant faisable à 3 720 TND : c'est un faux refus. Le Naive RAG, lui, dépasse le budget.

![S07](docs/captures/18_S07_comparer_4_faux_refus.png)

**S03 (4K, 32 Go, 1 To).**
- L'Agentic RAG trouve une configuration valide à 4 190 TND.
- Le Naive RAG choisit le `GPU-007`, trop long pour son boîtier (violation R4).

![S03](docs/captures/19_S03_comparer_4.png)

### Mode Direct (vrais appels à Gemini)

Demande : « PC gaming 1440p avec boîtier compact », budget 2 800 TND, les 4 systèmes. Le traitement a pris **111 s** au total.

| Système | Résultat |
|---|---|
| LLM seul | refuse. La latence affichée de 0 s s'explique très probablement par une réponse servie depuis le cache local `llm_cache/`. |
| Naive RAG | propose une configuration à 3 180 TND, hors budget, tout en écrivant que le budget est insuffisant : réponse incohérente |
| AI Agent | configuration valide à 2 730 TND |
| Agentic RAG | configuration valide à 2 720 TND, toutes les règles en vert |

![Direct saisie](docs/captures/20_direct_saisie.png)
![Direct résultat](docs/captures/21_direct_resultat_comparer_4.png)
![Direct règles](docs/captures/22_direct_agentic_rag_regles.png)

---

## 4. Défauts trouvés pendant le test et corrigés

| Défaut | Correction (`app.py`) |
|---|---|
| Pour les requêtes infaisables, l'en-tête affichait « Coût minimal (oracle) : None TND » | Il affiche désormais « aucun (requête infaisable) » |
| En comparaison des 4, la latence et les tokens étaient tronqués (« 46.… », « 24… ») | Valeurs arrondies en comparaison : « 47 s », « 24 k ». Le détail reste exact quand on choisit un seul système. |

Les 56 tests passent après ces corrections.

---

## 5. Limites connues (à dire pendant l'exposé)
- **Données fictives** : catalogue et règles de compatibilité sont des heuristiques pédagogiques, pas un vrai configurateur.
- **Agentic RAG** :
  - un faux refus sur S07, dans une répétition sur trois ;
  - un surcoût moyen de +306 TND par rapport au moins cher possible : il respecte les contraintes, mais sans minimiser le coût ;
  - ses refus ne chiffrent pas le minimum atteignable.
- **AI Agent** : il ne fonctionne que parce que les ids du catalogue sont prévisibles (`CPU-001`, …). Cela ne serait pas transposable à un vrai catalogue.
- **Mesures** : la latence dépend du réseau et de la charge chez Google. Les appels et les tokens mesurent mieux le coût relatif.

---

## 6. Refaire la vérification

```
.venv\Scripts\activate
python -m pytest                         # 56 tests
python -m scripts.validate_catalog
python -m scripts.oracle
python -m scripts.eval --cache-seul      # synthèse, sans appel LLM
streamlit run app.py                     # puis http://localhost:8501
```
