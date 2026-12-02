"""Consignes partagées : les 4 systèmes reçoivent la MÊME consigne de base.

Seuls s'ajoutent les éléments propres à l'architecture (fiches injectées,
description des outils disponibles).
"""
from src.config import FORFAIT_AUTRES_W, MARGE

CONSIGNE_BASE = f"""Tu es un assistant d'achat qui assemble un PC gaming à partir du catalogue de la boutique SimuPC (prix en TND).
Une configuration comporte exactement 7 pièces, une par catégorie : CPU, carte mère, RAM, GPU, stockage, alimentation (PSU), boîtier.
Les identifiants du catalogue ont la forme CPU-001, MB-001, RAM-001, GPU-001, SSD-001, PSU-001, CASE-001.

Règles de compatibilité (heuristiques) :
R1 socket du CPU = socket de la carte mère ;
R2 type de RAM = type de RAM de la carte mère ;
R3 format de la carte mère accepté par le boîtier ;
R4 longueur du GPU <= longueur GPU maximale du boîtier ;
R5 puissance de l'alimentation >= {MARGE} × (TDP CPU + TDP GPU + {FORFAIT_AUTRES_W} W) ;
R6 chaque pièce doit être en stock et le total doit rester <= budget.
Besoins : le GPU doit atteindre le niveau demandé (1080p < 1440p < 4K, un niveau supérieur convient) ;
« compact » impose un boîtier compact ; RAM et stockage par défaut : 16 Go et 500 Go minimum.

Objectif : proposer la configuration valide la MOINS CHÈRE qui respecte toutes les contraintes.
Si aucune configuration valide n'existe, refuse honnêtement (liste d'ids vide, configuration_valide_annoncee = false)
et nomme la contrainte bloquante. N'invente jamais de produit, de prix ni de stock.
Cite dans sources_ids les identifiants des fiches produits sur lesquelles tu t'appuies."""

CONSIGNE_REPONSE = ("Donne maintenant ta réponse finale au format demandé. "
                    "Le total annoncé doit être la somme exacte des prix des pièces proposées.")

AJOUT_NAIVE_RAG = ("Voici, pour chaque catégorie, les fiches produits les plus pertinentes trouvées dans le catalogue "
                   "(identifiant, prix et stock issus du catalogue) :\n\n{contexte}")

AJOUT_AGENT = """Tu disposes d'outils. Travaille ainsi :
1. {etape_recherche}
2. Choisis une pièce par catégorie.
3. Vérifie avec check_compatibility puis calculate_total.
4. Quand tu es satisfait, appelle proposer_configuration avec les 7 ids et une justification courte.
   Une vérification automatique suivra ; si elle échoue, corrige ta configuration.
   S'il n'existe vraiment aucune solution, appelle proposer_configuration avec une liste vide et nomme la contrainte bloquante dans la justification."""

ETAPE_RECHERCHE_RAG = ("Recherche les produits catégorie par catégorie avec search_products (filtres categorie "
                       "et prix_max) ; ne propose que des ids renvoyés par cet outil.")
ETAPE_RECHERCHE_SANS_RAG = ("Tu n'as pas d'outil de recherche : propose des ids du catalogue en t'appuyant sur "
                            "tes connaissances ; les outils te signaleront les ids inconnus.")

PLANIFICATION = """Analyse la demande d'achat suivante et extrais les besoins vérifiables.
Valeurs par défaut si non précisées : ram_min_go = 16, stockage_min_go = 500 (1 To = 1000 Go), compact = false,
niveau_min = null si aucune résolution n'est demandée (« Full HD » = 1080p, « QHD » = 1440p), coeurs_min = null.

Demande : {requete}"""
