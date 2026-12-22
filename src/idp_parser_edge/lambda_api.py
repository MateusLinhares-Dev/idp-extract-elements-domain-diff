from mangum import Mangum

from src.idp_parser_edge.main import app

handler = Mangum(app, lifespan="off")
