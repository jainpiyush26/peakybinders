from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="peakybinder")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Mounted last so API routes take precedence over the built frontend.
_dist = Path(__file__).resolve().parents[2] / "web" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
