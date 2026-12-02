"""Index vectoriel FAISS des fiches produits (une fiche = un chunk).

Les fiches ne contiennent ni prix ni stock : l'index sert uniquement à TROUVER
des produits. Toute donnée chiffrée est relue ensuite dans catalog.json.

Similarité cosinus = vecteurs normalisés + produit scalaire (MAX_INNER_PRODUCT).
"""
from functools import lru_cache

from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from src.catalog import charger_catalogue
from src.config import EMBEDDING_MODEL, FICHES_DIR, INDEX_DIR


@lru_cache(maxsize=1)
def embeddings() -> HuggingFaceEmbeddings:
    # normalize_embeddings=True : le produit scalaire devient la similarité cosinus.
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL,
                                 model_kwargs={"device": "cpu"},
                                 encode_kwargs={"normalize_embeddings": True})


def charger_fiches() -> list[Document]:
    """Une Document LangChain par fiche, avec id et catégorie en métadonnées."""
    cat = charger_catalogue()
    docs = []
    for pid, p in sorted(cat.items()):
        texte = (FICHES_DIR / f"{pid}.md").read_text(encoding="utf-8")
        docs.append(Document(page_content=texte, metadata={"id": pid, "cat": p["cat"]}))
    return docs


def construire_index() -> FAISS:
    """Construit l'index et le sauvegarde sur disque."""
    index = FAISS.from_documents(charger_fiches(), embeddings(),
                                 distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT)
    index.save_local(str(INDEX_DIR))
    return index


@lru_cache(maxsize=1)
def charger_index() -> FAISS:
    """Charge l'index depuis le disque (le construit au premier appel)."""
    if not (INDEX_DIR / "index.faiss").exists():
        return construire_index()
    # Le fichier .pkl est produit localement par construire_index() : désérialisation sûre ici.
    return FAISS.load_local(str(INDEX_DIR), embeddings(), allow_dangerous_deserialization=True,
                            distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT)


def rechercher(requete: str, k: int = 10, categorie: str | None = None) -> list[tuple[str, float]]:
    """Renvoie [(id, score)] des k fiches les plus proches (score = cosinus, plus grand = meilleur).

    Le filtre de catégorie s'applique sur les métadonnées de l'index.
    """
    index = charger_index()
    filtre = {"cat": categorie} if categorie else None
    # fetch_k élevé : avec 50 fiches, le filtre ne doit jamais manquer de candidats.
    res = index.similarity_search_with_score(requete, k=k, filter=filtre, fetch_k=60)
    return [(doc.metadata["id"], float(score)) for doc, score in res]


def texte_fiche(pid: str) -> str:
    return (FICHES_DIR / f"{pid}.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    construire_index()
    print(f"Index construit dans {INDEX_DIR}")
    for pid, s in rechercher("carte graphique 1440p pour boîtier compact", k=5):
        print(f"  {pid}  {s:.3f}")
