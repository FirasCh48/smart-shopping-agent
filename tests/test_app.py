"""Test de l'interface Streamlit en mode rejeu (sans réseau, sans clé API)."""
import pytest
from streamlit.testing.v1 import AppTest

from src.config import DEMO_CACHE_DIR, RACINE

pytestmark = pytest.mark.skipif(not any(DEMO_CACHE_DIR.glob("*.json")),
                                reason="demo_cache/ vide : lancer d'abord scripts.eval")


def test_app_mode_rejeu_comparaison():
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=120).run()
    assert not at.exception
    assert at.radio[0].value == "Rejeu hors ligne"
    assert any("Catalogue fictif" in w.value for w in at.warning)
    # comparaison des 4 systèmes : un sous-titre par système enregistré
    assert len(at.subheader) >= 2
    assert any("R1" in m.value for m in at.markdown)


def test_app_un_seul_systeme():
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=120).run()
    at.selectbox[0].select("Agentic RAG").run()
    assert not at.exception
    assert [s.value for s in at.subheader] == ["Agentic RAG"]
