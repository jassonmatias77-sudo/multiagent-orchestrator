"""Garante que o pacote forge seja importável nos testes (pytest/unittest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))