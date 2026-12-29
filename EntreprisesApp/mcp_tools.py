from mcp.types import ToolAnnotations

from config.mcp import mcp
from config.mcp_auth import entreprise_courante
from .serializers import EntrepriseSerializer


@mcp.resource(
    "transconnect://entreprises/moi",
    mime_type="application/json",
)
def entreprise_moi() -> dict:
    """Fiche de l'entreprise associee au compte MCP connecte."""
    entreprise = entreprise_courante()
    data = EntrepriseSerializer(entreprise).data
    data["type"] = entreprise.type_entreprise
    return data
