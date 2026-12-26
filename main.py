import os
from contextlib import asynccontextmanager
from threading import Lock

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.chat import router as chat_router
from api.knowledge import router as knowledge_router

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from processor.import_processor.main_graph import KBImportWorkflow
    from processor.query_processor.main_graph import KBQueryWorkflow

    app.state.query_workflow = KBQueryWorkflow()
    app.state.query_workflow.compile()
    app.state.import_workflow = KBImportWorkflow()
    app.state.import_workflow.graph
    app.state.import_lock = Lock()
    app.state.max_upload_bytes = int(os.getenv("KB_MAX_UPLOAD_BYTES", str(200 * 1024 * 1024)))
    if app.state.max_upload_bytes <= 0:
        raise ValueError("KB_MAX_UPLOAD_BYTES 必须为正整数")
    yield


app = FastAPI(title="掌柜智库 API", lifespan=lifespan)

cors_origins = os.getenv(
    "API_CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in cors_origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(chat_router)
app.include_router(knowledge_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
