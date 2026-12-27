from contextlib import asynccontextmanager
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from backend.main import app
from backend.mcp_server import app as mcp_app


@asynccontextmanager
async def lifespan(application):

    async with mcp_app.app.router.lifespan_context(
        mcp_app.app
    ):
        yield


app.router.lifespan_context = lifespan

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/frontend",
    StaticFiles(
        directory=str(FRONTEND_DIR),
        html=True
    ),
    name="frontend"
)

app.mount("/", mcp_app, name="mcp")