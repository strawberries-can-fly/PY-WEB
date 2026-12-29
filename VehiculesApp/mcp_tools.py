from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from config.mcp import mcp
from config.mcp_auth import entreprise_courante
from .models import Vehicule
from .serializers import VehiculeSerializer


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def mes_vehicules() -> list[dict]:
    """Liste les vehicules de l'entreprise de l'utilisateur connecte."""
    entreprise = entreprise_courante("transporteur")
    qs = entreprise.vehicules.order_by("immatriculation")
    return VehiculeSerializer(qs, many=True).data


@mcp.tool(annotations=ToolAnnotations(idempotent_hint=True))
def changer_disponibilite(vehicule_id: int, disponible: bool) -> dict:
    """Change la disponibilite d'un vehicule appartenant au transporteur connecte."""
    entreprise = entreprise_courante("transporteur")
    try:
        vehicule = Vehicule.objects.get(
            pk=vehicule_id,
            entreprise=entreprise,
        )
    except Vehicule.DoesNotExist:
        raise ToolError(f"Vehicule {vehicule_id} introuvable.")
    vehicule.disponible = disponible
    vehicule.save(update_fields=["disponible", "updated_at"])
    return VehiculeSerializer(vehicule).data
