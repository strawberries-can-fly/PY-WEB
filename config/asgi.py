import os

from django.conf import settings
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_app = get_asgi_application()
if settings.DEBUG:
    django_app = ASGIStaticFilesHandler(django_app)

from config.mcp import mcp

mcp_app = mcp.streamable_http_app()
MCP_PREFIXES = ("/mcp", "/.well-known/oauth-protected-resource")


async def application(scope, receive, send):
    if scope["type"] == "lifespan" or scope.get("path", "").startswith(MCP_PREFIXES):
        await mcp_app(scope, receive, send)
    else:
        await django_app(scope, receive, send)
