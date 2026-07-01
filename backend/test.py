from pathlib import Path
import httpx
import asyncio
import matplotlib as plt

IMAGE_PATH=Path(__file__).resolve().parent.parent / "test_data" / "DataSet"
IMAGE_RESULTS=Path(__file__).resolve().parent.parent / "test_data" / "DataSet" / "result.yaml"


def show_precision_accuracy_Graph():


def show_recall_f1score_graph():


async def fetch_data():
    async with httpx.AsyncClient() as client:
        response = await client.get('http://localhost:8000')
        

asyncio.run(fetch_data())