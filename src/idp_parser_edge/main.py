from fastapi import FastAPI
from src.idp_parser_edge.shared.adapters.http.exceptions_handler import register_exception_handlers
from src.idp_parser_edge.shared.adapters.inbound.router import router


def create_app():
    app = FastAPI(title="IDP parser edge", version="1.0.0")
    register_exception_handlers(app)
    app.include_router(router)
    return app


app = create_app()
