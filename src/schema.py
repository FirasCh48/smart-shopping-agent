"""Sortie commune aux 4 systèmes (cf. context.md §7).

Chaque système renvoie un `SortieSysteme`. L'évaluation ne lit que cet objet,
ce qui rend la comparaison automatique et équitable.
"""
from pydantic import BaseModel, Field


class ReponseLLM(BaseModel):
    """Réponse finale demandée au LLM (même format pour les 4 systèmes)."""
    ids: list[str] = Field(description="Identifiants catalogue des 7 pièces proposées (une par catégorie), "
                                       "liste vide si aucune configuration n'est proposée.")
    total_annonce_tnd: float | None = Field(description="Prix total annoncé en TND, ou null si aucune configuration.")
    configuration_valide_annoncee: bool = Field(description="true si une configuration conforme à toutes les "
                                                            "contraintes est proposée ; false en cas de refus.")
    justification: str = Field(description="Explication courte en français ; en cas de refus, nommer la "
                                           "contrainte bloquante.")
    sources_ids: list[str] = Field(description="Identifiants des fiches produits sur lesquelles s'appuie la "
                                               "réponse.")


class SortieSysteme(ReponseLLM):
    """Sortie complète : réponse du LLM + métriques mesurées par le code."""
    systeme: str
    nb_appels_llm: int = 0
    tokens: int = 0
    latence_s: float = 0.0
    trace: list[dict] = Field(default_factory=list, description="Étapes d'exécution (agents)")
    erreur: str | None = None  # erreur technique (API, parsing) : la réponse est alors vide
