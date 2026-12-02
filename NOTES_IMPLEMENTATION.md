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
