from contextlib import asynccontextmanager

from src.Test_pipline import calling_the_pipelines
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src import db
from src.constants import DATA_PATH
from src.routers import requests as requests_router
from src.routers import analyses as analyses_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="OCR Validation API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serves every saved step/crop image under data/{request_id}/{pipeline}/... at /files/...
app.mount("/files", StaticFiles(directory=str(DATA_PATH)), name="files")


app.include_router(requests_router.router)
app.include_router(analyses_router.router)







def main():
    import threading
    import uvicorn

    # threading.Thread(target=_wait_for_server_then_run_tests, daemon=True).start()
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
