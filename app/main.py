from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from .api import auth, health, ingredients, occasions, recipes, shop_sections, tags
from .api.problems import install_problem_details
from .config import get_settings

app = FastAPI(
    title="aleBibka",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

# request.session: a signed cookie holding user_id and Authlib's sign-in state
app.add_middleware(
    SessionMiddleware,
    secret_key=get_settings().session_secret.get_secret_value(),
    https_only=get_settings().session_https_only,
)

# every error as problem details (RFC 9457), also in OpenAPI
install_problem_details(app)

app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(recipes.router, prefix="/api/v1")
app.include_router(ingredients.router, prefix="/api/v1")
app.include_router(tags.router, prefix="/api/v1")
app.include_router(occasions.router, prefix="/api/v1")
app.include_router(shop_sections.router, prefix="/api/v1")
