from pathlib import Path

_BACKEND_ROOT = Path(__file__).parent.parent.parent   # → backend/
DATA_PATH = _BACKEND_ROOT / "data"
TEST_DATA = _BACKEND_ROOT / "test_data"



DATA_PATH.mkdir(exist_ok=True)

DOC_TYPES = {
    "passport", "driving_licence", "pan", "other",
    "commercial_invoice", "packing_list", "bill_of_lading",
    "certificate_of_origin", "bill_of_entry",
}

