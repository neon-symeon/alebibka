import contextlib
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.routing import Route

from .api import auth, health, ingredients, occasions, recipes, shop_sections, tags
from .api.problems import install_problem_details
from .config import get_settings
from .frontend import install_frontend
from .mcpServer import gateway
from .mcpServer.oauth import oauth_routes
from .services.media import MEDIA_URL


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Start the MCP server's session manager; a mounted app's own lifespan never runs."""
    async with gateway.lifespan(app):
        yield


app = FastAPI(
    lifespan=lifespan,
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

# the MCP server for agents, before the frontend that answers every other path
# routes, not a mount: a mount answers /mcp with a redirect to /mcp/, and a POST
# redirected loses its body in some clients
app.router.routes.append(Route("/mcp", gateway))
app.router.routes.append(Route("/mcp/", gateway))
# the OAuth routes agents use to get a token; they belong to the main app, because the
# gateway hands the MCP app nothing but /mcp
_public_url = get_settings().public_url
if _public_url is not None:
    app.router.routes.extend(oauth_routes(_public_url))

# recipe photos; StaticFiles refuses a missing folder, so a fresh checkout makes it
media_dir = get_settings().media_dir
media_dir.mkdir(parents=True, exist_ok=True)
app.mount(MEDIA_URL, StaticFiles(directory=media_dir), name="media")

# the React build at /, after every API route and /media
install_frontend(app, get_settings().frontend_dir)
