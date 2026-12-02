# Synthèse — 2 requêtes × 1 répétition(s)

Catalogue fictif, règles heuristiques. Modèle : google_genai / gemini-3.5-flash-lite, température 0.
Exécutions abouties : 8 sur 8 prévues (erreurs techniques et exécutions manquantes exclues des critères).
Valeurs : moyenne ± écart-type entre répétitions.

| Système     |   Exécutions |   Succès global (%) | Exactitude ids (%)   | Prix exacts (%)   | Respect contraintes (%)   | Violations / config   | Fidélité sources (%)   |   Refus honnête (%) |   Faux refus (%) | Écart optimum (TND)   |   Latence médiane (s) |   Latence max (s) |   Appels LLM |   Tokens |   Erreurs techniques (exclues) |
|:------------|-------------:|--------------------:|:---------------------|:------------------|:--------------------------|:----------------------|:-----------------------|--------------------:|-----------------:|:----------------------|----------------------:|------------------:|-------------:|---------:|-------------------------------:|
| LLM seul    |            2 |                  50 | —                    | —                 | —                         | —                     | —                      |                 100 |              100 | —                     |                   1.2 |                 2 |          1   |    512.5 |                              0 |
| Naive RAG   |            2 |                  50 | —                    | —                 | —                         | —                     | 100.0                  |                 100 |              100 | —                     |                   8.1 |                15 |          1   |   1941.5 |                              0 |
| AI Agent    |            2 |                 100 | 100.0                | 100.0             | 100.0                     | 0.0                   | 100.0                  |                 100 |                0 | 130.0                 |                  30.2 |                47 |         13.5 |  22830.5 |                              0 |
| Agentic RAG |            2 |                 100 | 100.0                | 100.0             | 100.0                     | 0.0                   | 100.0                  |                 100 |                0 | 300.0                 |                  61.6 |                70 |         14   |  62862.5 |                              0 |
