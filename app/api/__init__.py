"""REST API package. Run:  uvicorn app.api:app  then open /docs"""
from app.api.main import create_app

app = create_app()
