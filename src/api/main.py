import sys
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

app = FastAPI(title="HongLouMeng RAG", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

from src.api.routes_ask import router as ask_router
from src.api.routes_graph import router as graph_router

app.include_router(ask_router)
app.include_router(graph_router)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/", response_class=HTMLResponse)
def index():
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>HongLouMeng RAG</h1>")

@app.get("/graph", response_class=HTMLResponse)
def graph_viz():
    viz_path = ROOT_DIR / "scripts" / "graph_viz.html"
    return HTMLResponse(viz_path.read_text(encoding="utf-8"))
