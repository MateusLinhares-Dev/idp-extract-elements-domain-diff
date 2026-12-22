import logging

from fastapi import FastAPI

from src.idp_parser_edge.modules.consumers.adapters.inbound.auth import router as auth_router
from src.idp_parser_edge.modules.consumers.adapters.inbound.router import router as consumers_router
from src.idp_parser_edge.shared.adapters.http.exceptions_handler import register_exception_handlers
from src.idp_parser_edge.shared.adapters.inbound.router import health_router
from src.idp_parser_edge.shared.adapters.inbound.router import router as idp_router
from src.idp_parser_edge.shared.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    logging.getLogger().setLevel(get_settings().log_level)
    app = FastAPI(title="EDGE IDP", version="1.0.0")
    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(consumers_router)
    app.include_router(idp_router)
    app.include_router(health_router)
    return app


app = create_app()
