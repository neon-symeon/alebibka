"""Google sign-in client (OpenID Connect) through Authlib."""

from authlib.integrations.starlette_client import OAuth

from .config import get_settings

# Google publishes its endpoints and signing keys here; Authlib reads them on first use
GOOGLE_METADATA_URL = "https://accounts.google.com/.well-known/openid-configuration"

oauth = OAuth()
oauth.register(
    name="google",
    server_metadata_url=GOOGLE_METADATA_URL,
    client_id=get_settings().google_client_id,
    client_secret=get_settings().google_client_secret.get_secret_value(),
    client_kwargs={"scope": "openid email profile"},
)
