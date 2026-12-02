"""Scripts en ligne de commande (à lancer avec `python -m scripts.<nom>`)."""
import sys

# La console Windows utilise cp1252 par défaut : on force l'UTF-8 pour les accents.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
