"""Configuration centrale : chemins, constantes métier et paramètres LLM.

Toutes les constantes affichées dans l'interface et le README viennent d'ici.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

# --- Chemins ---------------------------------------------------------------
DATA_DIR = RACINE / "data"
CATALOG_PATH = DATA_DIR / "catalog.json"
QUERIES_PATH = DATA_DIR / "test_queries.json"
FICHES_DIR = DATA_DIR / "fiches"
INDEX_DIR = RACINE / "index_faiss"
LLM_CACHE_DIR = RACINE / "llm_cache"
TRACES_DIR = RACINE / "traces"
DEMO_CACHE_DIR = RACINE / "demo_cache"
RESULTS_DIR = RACINE / "results"

# --- Règle R5 (alimentation) : heuristique pédagogique ----------------------
# psu.puissance_w >= MARGE * (cpu.tdp_w + gpu.tdp_w + FORFAIT_AUTRES_W)
MARGE = 1.25
FORFAIT_AUTRES_W = 75

# --- Besoins utilisateur ----------------------------------------------------
# Un niveau supérieur satisfait un niveau inférieur.
NIVEAUX = {"1080p": 1, "1440p": 2, "4K": 3}
RAM_MIN_GO_DEFAUT = 16
STOCKAGE_MIN_GO_DEFAUT = 500  # 1 To = 1000 Go ; un HDD est accepté

# Catégories canoniques (une pièce de chaque, quantité 1).
CATEGORIES = ["cpu", "carte_mere", "ram", "gpu", "stockage", "psu", "boitier"]

# Table de correspondance : casse du JSON -> catégorie canonique.
# Le JSON n'est pas réécrit (cf. NOTES_IMPLEMENTATION.md).
CATEGORIE_ALIAS = {
    "CPU": "cpu", "cpu": "cpu",
    "carte_mere": "carte_mere", "carte mère": "carte_mere", "carte_mère": "carte_mere",
    "RAM": "ram", "ram": "ram",
    "GPU": "gpu", "gpu": "gpu",
    "stockage": "stockage", "SSD": "stockage",
    "PSU": "psu", "psu": "psu", "alimentation": "psu",
    "boitier": "boitier", "boîtier": "boitier",
}

# --- Agent ------------------------------------------------------------------
MAX_ITER = 5            # itérations max de la boucle de correction
TOP_K_NAIVE_PAR_CATEGORIE = 3  # Naive RAG : fiches par catégorie (7 recherches -> 21 fiches)
TOP_K_OUTIL = 5         # produits renvoyés par search_products

# --- Évaluation --------------------------------------------------------------
# Au-delà de ce seuil, une exécution est une anomalie technique (nouvelles tentatives du
# fournisseur pendant un quota épuisé, mise en veille…) : comptée comme erreur et exclue.
LATENCE_MAX_S = 600

# --- Embeddings -------------------------------------------------------------
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# --- LLM (fournisseur interchangeable via .env) ------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "")   # ex. "openai", "anthropic", "google_genai"
LLM_MODEL = os.getenv("LLM_MODEL", "")         # ex. nom du modèle chez ce fournisseur
LLM_TEMPERATURE = 0.0
