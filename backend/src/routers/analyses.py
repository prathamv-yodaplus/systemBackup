from fastapi import APIRouter

from src import db

router = APIRouter(tags=["analyses"])


@router.get("/analyses")
def list_analyses():
    """History — one summary row per request across all pipelines that have run."""
    return db.list_analyses()
