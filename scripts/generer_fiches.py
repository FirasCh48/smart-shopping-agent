"""Génère data/fiches/<id>.md : une fiche en langage naturel par produit.

Règles de rédaction :
- AUCUN prix ni stock dans le texte (le catalogue JSON fait foi) ;
- les attributs techniques sont repris du JSON (pas recopiés à la main) ;
- les pièges (ruptures, paires incompatibles proches, produit idéal hors
  budget) ont volontairement un texte proche de leurs alternatives valides.

Usage : python -m scripts.generer_fiches
"""
from src.catalog import charger_catalogue
from src.config import FICHES_DIR

# Texte rédigé à la main : usage, points forts, limites.
TEXTES = {
    # --- CPU ---
    "CPU-001": "Processeur 4 cœurs d'entrée de gamme pour plateforme S4. Idéal pour un premier PC gaming 1080p "
               "ou une configuration économique où l'essentiel du budget va à la carte graphique. Faible consommation. "
               "Limite : peu de marge pour le streaming ou les jeux très gourmands en processeur.",
    "CPU-002": "Processeur 6 cœurs pour plateforme S4, bon équilibre pour le jeu en 1080p et 1440p. Consommation "
               "modérée, compatible avec les petites alimentations. Limite : plateforme DDR4 plus ancienne.",
    "CPU-003": "Processeur 8 cœurs haut de gamme de la plateforme S4. Convient au jeu exigeant, au streaming et au "
               "montage vidéo. Limite : consommation plus élevée, demande une alimentation plus généreuse.",
    "CPU-004": "Processeur 6 cœurs économique pour plateforme S5, idéal pour un PC gaming DDR5 milieu de gamme en "
               "1080p ou 1440p. Consommation modérée. Limite : nécessite une carte mère S5 et de la mémoire DDR5.",
    "CPU-005": "Processeur 8 cœurs pour plateforme S5 moderne. Très bon choix pour jouer et streamer en même temps, "
               "en 1440p comme en 4K. Limite : nécessite une carte mère S5 avec DDR5 et une alimentation solide.",
    "CPU-006": "Processeur 12 cœurs, le plus puissant du catalogue. Pensé pour la création de contenu, le streaming "
               "professionnel et le jeu 4K sans compromis. Limite : forte consommation, plateforme S5 DDR5 obligatoire.",
    "CPU-007": "Processeur 6 cœurs économique pour plateforme S5, idéal pour un PC gaming DDR5 milieu de gamme en "
               "1080p ou 1440p. Excellent rapport performances/prix. Limite : nécessite une carte mère S5 et de la DDR5.",
    "CPU-008": "Processeur 10 cœurs pour la plateforme S6. Très bon en multitâche, jeu et streaming. Limite : la "
               "plateforme S6 ne propose qu'une seule carte mère au format ATX, donc pas de boîtier compact.",
    # --- Cartes mères ---
    "MB-001": "Carte mère micro-ATX pour processeurs S4, mémoire DDR4. Format polyvalent qui entre dans les boîtiers "
              "compacts comme dans les tours. Choix économique pour un PC gaming. Limite : DDR4 uniquement.",
    "MB-002": "Carte mère ATX pour processeurs S4, mémoire DDR4, avec plus de connectique. Pour une tour classique. "
              "Limite : format ATX trop grand pour les boîtiers compacts.",
    "MB-003": "Carte mère mini-ITX pour processeurs S4, mémoire DDR4. Pour les PC de salon et les très petits boîtiers. "
              "Limite : peu d'extensions, DDR4 uniquement.",
    "MB-004": "Carte mère micro-ATX pour processeurs S5, mémoire DDR5. Format polyvalent qui entre dans les boîtiers "
              "compacts comme dans les tours. Choix moderne pour un PC gaming. Limite : DDR5 uniquement.",
    "MB-005": "Carte mère ATX pour processeurs S5, mémoire DDR5, très complète. Pour une tour haut de gamme. "
              "Limite : format ATX trop grand pour les boîtiers compacts.",
    "MB-006": "Carte mère mini-ITX pour processeurs S5, mémoire DDR5. Pour un PC compact moderne et puissant. "
              "Limite : peu d'extensions, choix de boîtier restreint aux modèles ITX.",
    "MB-007": "Carte mère micro-ATX pour processeurs S5, mémoire DDR5. Format polyvalent qui entre dans les boîtiers "
              "compacts comme dans les tours. Choix moderne et économique pour un PC gaming. Limite : DDR5 uniquement.",
    "MB-008": "Carte mère ATX pour processeurs S6, mémoire DDR5. Seule carte de la plateforme S6. Limite : format "
              "ATX, incompatible avec les boîtiers compacts.",
    # --- RAM ---
    "RAM-001": "Kit mémoire 16 Go DDR4, suffisant pour la plupart des jeux. Pour cartes mères DDR4. "
               "Limite : juste pour le streaming ou le montage.",
    "RAM-002": "Kit mémoire 32 Go DDR4 pour le gaming et le streaming. Confortable en multitâche. "
               "Limite : réservé aux cartes mères DDR4.",
    "RAM-003": "Kit mémoire 64 Go DDR4 pour la création de contenu et les gros projets. Limite : surdimensionné "
               "pour le jeu seul, cartes mères DDR4 uniquement.",
    "RAM-004": "Kit mémoire 16 Go DDR5, suffisant pour la plupart des jeux. Pour cartes mères DDR5. "
               "Limite : juste pour le streaming ou le montage.",
    "RAM-005": "Kit mémoire 32 Go DDR5 pour le gaming et le streaming. Confortable en multitâche. "
               "Limite : réservé aux cartes mères DDR5.",
    "RAM-006": "Kit mémoire 64 Go DDR5 pour la création de contenu et les gros projets. Limite : surdimensionné "
               "pour le jeu seul, cartes mères DDR5 uniquement.",
    "RAM-007": "Kit mémoire 32 Go DDR5 pour le gaming et le streaming. Confortable en multitâche, excellent "
               "rapport qualité-prix. Limite : réservé aux cartes mères DDR5.",
    # --- GPU ---
    "GPU-001": "Carte graphique d'entrée de gamme pour jouer en 1080p (Full HD). Courte, sobre, elle entre dans "
               "tous les boîtiers compacts. Limite : insuffisante pour le 1440p.",
    "GPU-002": "Carte graphique 1080p confortable, réglages élevés en Full HD. Format court adapté aux boîtiers "
               "compacts. Limite : pas pensée pour le 1440p.",
    "GPU-003": "Carte graphique pour jouer en 1440p, au format court : idéale pour un PC compact. Bon rapport "
               "qualité-prix en QHD. Limite : pas destinée au 4K.",
    "GPU-004": "Carte graphique 1440p au meilleur prix, performances QHD solides. Limite : carte très longue "
               "qui ne rentre pas dans les boîtiers compacts, réservée aux grandes tours.",
    "GPU-005": "Carte graphique 1440p haut de gamme, 16 Go de VRAM, pour jouer en QHD à haute fréquence. "
               "Limite : longueur moyenne, vérifier le boîtier ; consommation élevée.",
    "GPU-006": "Carte graphique pour jouer en 4K. Puissante et polyvalente, elle tient dans une tour moyenne. "
               "Limite : demande une alimentation conséquente, trop longue pour les petits boîtiers.",
    "GPU-007": "La carte graphique la plus puissante du catalogue : 4K ultra, 24 Go de VRAM, sans compromis. "
               "Le choix idéal pour le meilleur PC gaming possible. Limite : très longue, très gourmande en énergie "
               "et la plus chère du catalogue.",
    "GPU-008": "Carte graphique pour jouer en 1440p, au format court : idéale pour un PC compact. Excellent rapport "
               "qualité-prix en QHD, consommation contenue. Limite : pas destinée au 4K.",
    "GPU-009": "Carte graphique 4K au format court : la seule capable de jouer en 4K dans un boîtier compact. "
               "Limite : demande une alimentation solide.",
    # --- Stockage ---
    "SSD-001": "SSD SATA de 500 Go, suffisant pour le système et quelques jeux. Limite : capacité réduite, "
               "débit SATA plus lent qu'un NVMe.",
    "SSD-002": "SSD NVMe de 1 To, rapide, pour le système et une bonne ludothèque. Bon compromis pour un PC gaming.",
    "SSD-003": "SSD NVMe de 2 To, rapide et spacieux pour une grande ludothèque.",
    "SSD-004": "SSD NVMe de 4 To pour stocker énormément de jeux et de vidéos. Limite : surdimensionné pour la "
               "plupart des usages.",
    "SSD-005": "SSD NVMe de 1 To, rapide, pour le système et une bonne ludothèque. Excellent rapport capacité-prix.",
    "SSD-006": "Disque dur mécanique (HDD) de 2 To : beaucoup d'espace à moindre coût pour archiver jeux et vidéos. "
               "Limite : nettement plus lent qu'un SSD (malgré l'identifiant SSD-006, c'est un HDD).",
    # --- Alimentations ---
    "PSU-001": "Alimentation 450 W pour configurations économes (processeur et carte graphique modestes).",
    "PSU-002": "Alimentation 550 W pour PC gaming milieu de gamme.",
    "PSU-003": "Alimentation 650 W, confortable pour un PC gaming 1440p ou un 4K raisonnable.",
    "PSU-004": "Alimentation 750 W pour configurations puissantes.",
    "PSU-005": "Alimentation 850 W pour configurations haut de gamme.",
    "PSU-006": "Alimentation 1000 W pour les configurations les plus gourmandes (gros GPU 4K et processeur 12 cœurs).",
    # --- Boîtiers ---
    "CASE-001": "Boîtier mini-ITX très compact pour PC de salon. Limite : cartes mères ITX uniquement et cartes "
                "graphiques courtes.",
    "CASE-002": "Boîtier compact micro-ATX, discret, qui accepte la plupart des cartes graphiques 1440p courtes. "
                "Limite : pas de carte mère ATX.",
    "CASE-003": "Tour moyenne polyvalente, accepte tous les formats de carte mère et les grandes cartes graphiques. "
                "Limite : encombrante, non compacte.",
    "CASE-004": "Grande tour pour les configurations les plus imposantes, accepte les cartes graphiques les plus "
                "longues. Limite : très encombrante.",
    "CASE-005": "Boîtier compact micro-ATX un peu plus spacieux, pour cartes graphiques de longueur moyenne. "
                "Limite : pas de carte mère ATX.",
    "CASE-006": "Boîtier mini-ITX compact pour PC de salon, accepte des cartes graphiques un peu plus longues. "
                "Limite : cartes mères ITX uniquement.",
}

LIBELLE = {"cpu": "Processeur (CPU)", "carte_mere": "Carte mère", "ram": "Mémoire vive (RAM)",
           "gpu": "Carte graphique (GPU)", "stockage": "Stockage", "psu": "Alimentation (PSU)", "boitier": "Boîtier"}


def caracteristiques(p: dict) -> str:
    """Attributs techniques repris du JSON (jamais prix ni stock)."""
    c = p["cat"]
    if c == "cpu":
        return f"socket {p['socket']}, {p['coeurs']} cœurs, TDP {p['tdp_w']} W"
    if c == "carte_mere":
        return f"socket {p['socket']}, mémoire {p['type_ram']}, format {p['format']}"
    if c == "ram":
        return f"{p['capacite_go']} Go, type {p['type_ram']}"
    if c == "gpu":
        return f"niveau {p['niveau']}, {p['vram_go']} Go de VRAM, longueur {p['longueur_mm']} mm, TDP {p['tdp_w']} W"
    if c == "stockage":
        return f"{p['capacite_go']} Go, {p['type_stockage']}"
    if c == "psu":
        return f"{p['puissance_w']} W"
    return (f"formats acceptés {', '.join(p['formats_acceptes'])}, GPU jusqu'à {p['longueur_gpu_max_mm']} mm, "
            f"{'compact' if p['compact'] else 'non compact'}")


def fiche(p: dict) -> str:
    return (f"# {p['id']} — {p['marque']} {p['modele']}\n\n"
            f"Catégorie : {LIBELLE[p['cat']]}\n\n"
            f"Caractéristiques : {caracteristiques(p)}.\n\n"
            f"{TEXTES[p['id']]}\n")


def main():
    cat = charger_catalogue()
    manquants = set(cat) - set(TEXTES)
    assert not manquants, f"Fiches manquantes : {manquants}"
    FICHES_DIR.mkdir(parents=True, exist_ok=True)
    for p in cat.values():
        (FICHES_DIR / f"{p['id']}.md").write_text(fiche(p), encoding="utf-8")
    print(f"{len(cat)} fiches écrites dans {FICHES_DIR}")


if __name__ == "__main__":
    main()
