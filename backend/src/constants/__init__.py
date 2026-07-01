from pathlib import Path

_BACKEND_ROOT = Path(__file__).parent.parent.parent   # → backend/
DATA_PATH = _BACKEND_ROOT / "data"
TEST_DATA = _BACKEND_ROOT / "test_data"