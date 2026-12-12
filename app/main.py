from fastapi import FastAPI

from app.api.routes import router
from app.core.config import get_settings

app = FastAPI(title="BILLA & jö Spend Optimizer", version="0.1.0")
app.include_router(router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "environment": get_settings().app_env}
