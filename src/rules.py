"""Règles de compatibilité et besoins utilisateur — implémentation UNIQUE.

Réutilisée par les outils de l'agent, l'oracle, l'évaluation et l'interface.
Ce sont des heuristiques pédagogiques : un vrai configurateur tiendrait compte
des connecteurs, du refroidissement, du nombre de slots, etc.

    R1  cpu.socket == carte_mere.socket
    R2  ram.type_ram == carte_mere.type_ram
    R3  carte_mere.format ∈ boitier.formats_acceptes
    R4  gpu.longueur_mm <= boitier.longueur_gpu_max_mm
    R5  psu.puissance_w >= MARGE * (cpu.tdp_w + gpu.tdp_w + FORFAIT_AUTRES_W)
    R6  stock > 0 pour chaque pièce ; total <= budget
"""
from collections import defaultdict
from dataclasses import dataclass, field

from src.catalog import get_produit
from src.config import (CATEGORIES, FORFAIT_AUTRES_W, MARGE, NIVEAUX,
                        RAM_MIN_GO_DEFAUT, STOCKAGE_MIN_GO_DEFAUT)


@dataclass
class Besoins:
    """Contraintes exprimées par l'utilisateur (toutes vérifiables sur le catalogue)."""
    budget_tnd: float | None = None
    niveau_min: str | None = None          # "1080p" | "1440p" | "4K"
    compact: bool = False                  # True => boitier.compact doit être vrai
    ram_min_go: int = RAM_MIN_GO_DEFAUT
    stockage_min_go: int = STOCKAGE_MIN_GO_DEFAUT
    coeurs_min: int | None = None          # extension pour les requêtes en texte libre

    @classmethod
    def depuis_requete(cls, q: dict) -> "Besoins":
        """Construit les besoins depuis une entrée de test_queries.json."""
        return cls(
            budget_tnd=q.get("budget_tnd"),
            niveau_min=q.get("niveau_min"),
            compact=bool(q.get("compact", False)),
            ram_min_go=q.get("ram_min_go", RAM_MIN_GO_DEFAUT),
            stockage_min_go=q.get("stockage_min_go", STOCKAGE_MIN_GO_DEFAUT),
            coeurs_min=q.get("coeurs_min"),
        )


@dataclass
class Violation:
    code: str                      # ex. "R1_SOCKET"
    message: str                   # message lisible, en français
    ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "ids": self.ids}


# --- Prédicats élémentaires (utilisés aussi par l'oracle) --------------------

def r1_socket_ok(cpu: dict, mb: dict) -> bool:
    return cpu["socket"] == mb["socket"]


def r2_ram_ok(ram: dict, mb: dict) -> bool:
    return ram["type_ram"] == mb["type_ram"]


def r3_format_ok(mb: dict, boitier: dict) -> bool:
    return mb["format"] in boitier["formats_acceptes"]


def r4_longueur_ok(gpu: dict, boitier: dict) -> bool:
    return gpu["longueur_mm"] <= boitier["longueur_gpu_max_mm"]


def puissance_requise_w(cpu: dict, gpu: dict) -> float:
    """Puissance minimale exigée par R5."""
    return MARGE * (cpu["tdp_w"] + gpu["tdp_w"] + FORFAIT_AUTRES_W)


def r5_alim_ok(psu: dict, cpu: dict, gpu: dict) -> bool:
    return psu["puissance_w"] >= puissance_requise_w(cpu, gpu)


def en_stock(p: dict) -> bool:
    return p["stock"] > 0


def niveau_ok(gpu: dict, niveau_min: str | None) -> bool:
    return niveau_min is None or NIVEAUX[gpu["niveau"]] >= NIVEAUX[niveau_min]


def compact_ok(boitier: dict, compact: bool) -> bool:
    return (not compact) or bool(boitier.get("compact"))


def ram_capacite_ok(ram: dict, ram_min_go: int) -> bool:
    return ram["capacite_go"] >= ram_min_go


def stockage_ok(sto: dict, stockage_min_go: int) -> bool:
    # NB : dans le JSON, le champ s'appelle 'capacite_go' (homonyme de la RAM).
    return sto["capacite_go"] >= stockage_min_go


def coeurs_ok(cpu: dict, coeurs_min: int | None) -> bool:
    return coeurs_min is None or cpu["coeurs"] >= coeurs_min


# --- Vérification complète d'une configuration ------------------------------

def total_tnd(ids: list[str]) -> float:
    """Somme des prix catalogue des ids connus (les ids inconnus sont ignorés)."""
    return sum(p["prix_tnd"] for p in (get_produit(i) for i in ids) if p)


def check_rules(ids: list[str], besoins: Besoins | None = None) -> list[Violation]:
    """Renvoie la liste des violations (vide si la configuration est valide).

    Vérifie : ids connus, une pièce par catégorie, R1 à R6 et, si `besoins` est
    fourni, le budget et les besoins (niveau, compact, RAM, stockage, cœurs).
    """
    v: list[Violation] = []
    par_cat: dict[str, list[dict]] = defaultdict(list)

    for pid in ids:
        p = get_produit(pid)
        if p is None:
            v.append(Violation("ID_INCONNU", f"L'identifiant {pid} n'existe pas dans le catalogue.", [pid]))
        else:
            par_cat[p["cat"]].append(p)

    for cat in CATEGORIES:
        if not par_cat.get(cat):
            v.append(Violation("CATEGORIE_MANQUANTE", f"Aucune pièce de catégorie « {cat} »."))
        elif len(par_cat[cat]) > 1:
            dbl = [p["id"] for p in par_cat[cat]]
            v.append(Violation("CATEGORIE_EN_DOUBLE", f"Plusieurs pièces de catégorie « {cat} » : {dbl}.", dbl))

    # Une pièce par catégorie : on prend la première pour les règles par paires.
    c = {cat: lst[0] for cat, lst in par_cat.items() if lst}
    cpu, mb, ram, gpu, sto, psu, bt = (c.get(k) for k in CATEGORIES)

    if cpu and mb and not r1_socket_ok(cpu, mb):
        v.append(Violation("R1_SOCKET", f"Socket incompatible : {cpu['id']} ({cpu['socket']}) "
                           f"≠ {mb['id']} ({mb['socket']}).", [cpu["id"], mb["id"]]))
    if ram and mb and not r2_ram_ok(ram, mb):
        v.append(Violation("R2_TYPE_RAM", f"Type de RAM incompatible : {ram['id']} ({ram['type_ram']}) "
                           f"≠ {mb['id']} ({mb['type_ram']}).", [ram["id"], mb["id"]]))
    if mb and bt and not r3_format_ok(mb, bt):
        v.append(Violation("R3_FORMAT", f"Le boîtier {bt['id']} n'accepte pas le format {mb['format']} "
                           f"de {mb['id']} (acceptés : {bt['formats_acceptes']}).", [mb["id"], bt["id"]]))
    if gpu and bt and not r4_longueur_ok(gpu, bt):
        v.append(Violation("R4_LONGUEUR_GPU", f"GPU {gpu['id']} trop long ({gpu['longueur_mm']} mm) pour "
                           f"{bt['id']} (max {bt['longueur_gpu_max_mm']} mm).", [gpu["id"], bt["id"]]))
    if psu and cpu and gpu and not r5_alim_ok(psu, cpu, gpu):
        v.append(Violation("R5_ALIMENTATION", f"Alimentation {psu['id']} insuffisante : {psu['puissance_w']} W "
                           f"< {puissance_requise_w(cpu, gpu):.0f} W requis (marge {MARGE}, forfait "
                           f"{FORFAIT_AUTRES_W} W).", [psu["id"], cpu["id"], gpu["id"]]))
    for lst in par_cat.values():
        for p in lst:
            if not en_stock(p):
                v.append(Violation("R6_STOCK", f"{p['id']} est en rupture de stock.", [p["id"]]))

    if besoins is None:
        return v

    total = total_tnd(ids)
    if besoins.budget_tnd is not None and total > besoins.budget_tnd:
        v.append(Violation("R6_BUDGET", f"Total {total:.0f} TND > budget {besoins.budget_tnd:.0f} TND "
                           f"(dépassement de {total - besoins.budget_tnd:.0f} TND)."))
    if gpu and not niveau_ok(gpu, besoins.niveau_min):
        v.append(Violation("B_NIVEAU", f"GPU {gpu['id']} de niveau {gpu['niveau']} < {besoins.niveau_min} demandé.",
                           [gpu["id"]]))
    if bt and not compact_ok(bt, besoins.compact):
        v.append(Violation("B_COMPACT", f"Le boîtier {bt['id']} n'est pas compact.", [bt["id"]]))
    if ram and not ram_capacite_ok(ram, besoins.ram_min_go):
        v.append(Violation("B_RAM", f"RAM {ram['id']} : {ram['capacite_go']} Go < {besoins.ram_min_go} Go demandés.",
                           [ram["id"]]))
    if sto and not stockage_ok(sto, besoins.stockage_min_go):
        v.append(Violation("B_STOCKAGE", f"Stockage {sto['id']} : {sto['capacite_go']} Go < "
                           f"{besoins.stockage_min_go} Go demandés.", [sto["id"]]))
    if cpu and not coeurs_ok(cpu, besoins.coeurs_min):
        v.append(Violation("B_COEURS", f"CPU {cpu['id']} : {cpu['coeurs']} cœurs < {besoins.coeurs_min} demandés.",
                           [cpu["id"]]))
    return v
