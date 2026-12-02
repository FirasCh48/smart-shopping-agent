# Synthèse — 2 requêtes × 1 répétition(s)

Catalogue fictif, règles heuristiques. Valeurs : moyenne ± écart-type entre répétitions.

| Système     |   Succès global (%) | Exactitude ids (%)   | Prix exacts (%)   | Respect contraintes (%)   | Violations / config   | Fidélité sources (%)   |   Refus honnête (%) |   Faux refus (%) | Écart optimum (TND)   |   Latence (s) |   Appels LLM |   Tokens |   Erreurs techniques |
|:------------|--------------------:|:---------------------|:------------------|:--------------------------|:----------------------|:-----------------------|--------------------:|-----------------:|:----------------------|--------------:|-------------:|---------:|---------------------:|
| LLM seul    |                  50 | —                    | —                 | —                         | —                     | —                      |                 100 |              100 | —                     |           1.2 |          1   |    512.5 |                    0 |
| Naive RAG   |                  50 | —                    | —                 | —                         | —                     | 100.0                  |                 100 |              100 | —                     |           8.1 |          1   |   1941.5 |                    0 |
| AI Agent    |                 100 | 100.0                | 100.0             | 100.0                     | 0.0                   | 100.0                  |                 100 |                0 | 130.0                 |          30.2 |         13.5 |  22830.5 |                    0 |
| Agentic RAG |                 100 | 100.0                | 100.0             | 100.0                     | 0.0                   | 100.0                  |                 100 |                0 | 300.0                 |          61.6 |         14   |  62862.5 |                    0 |
