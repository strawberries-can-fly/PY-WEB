from typing import Annotated

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from config.mcp import mcp
from config.mcp_auth import entreprise_courante
from config.mcp_utils import enregistrer
from ExpeditionsApp.models import Expedition
from .models import Offre
from .serializers import OffreSerializer


@mcp.tool()
def proposer_offre(
    reference: Annotated[str, Field(description="Reference de l'expedition, ex. EXP-26-00001")],
    vehicule_id: Annotated[int, Field(description="Identifiant d'un de vos vehicules")],
    prix_tnd: Annotated[float, Field(description="Prix propose en dinars tunisiens")],
    delai_jours: Annotated[int, Field(description="Delai de livraison en jours")],
) -> dict:
    """Propose une offre sur une expedition publiee au nom du transporteur connecte."""
    entreprise = entreprise_courante("transporteur")
    expedition = Expedition.objects.filter(reference=reference).first()
    if expedition is None:
        raise ToolError(f"Aucune expedition {reference}.")
    serializer = OffreSerializer(data={
        "expedition": expedition.pk,
        "vehicule": vehicule_id,
        "prix": prix_tnd,
        "delai_jours": delai_jours,
    })
    return enregistrer(serializer, transporteur=entreprise)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def offres_recues(reference: str) -> list[dict]:
    """Liste les offres d'une expedition appartenant au chargeur connecte."""
    entreprise = entreprise_courante("chargeur")
    expedition = Expedition.objects.filter(
        reference=reference,
        entreprise=entreprise,
    ).first()
    if expedition is None:
        raise ToolError("Expedition introuvable.")
    return OffreSerializer(
        expedition.offres.order_by("prix", "delai_jours"),
        many=True,
    ).data


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
def retirer_offre(offre_id: int) -> dict:
    """Retire une offre proposee appartenant au transporteur connecte."""
    entreprise = entreprise_courante("transporteur")
    offre = Offre.objects.filter(
        pk=offre_id,
        transporteur=entreprise,
        statut=Offre.Statut.PROPOSEE,
    ).first()
    if offre is None:
        raise ToolError("Offre introuvable.")
    offre.statut = Offre.Statut.RETIREE
    offre.save(update_fields=["statut", "updated_at"])
    return OffreSerializer(offre).data


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
def accepter_offre(offre_id: int) -> dict:
    """Accepte une offre proposee pour une expedition du chargeur connecte."""
    entreprise = entreprise_courante("chargeur")
    offre = Offre.objects.filter(
        pk=offre_id,
        expedition__entreprise=entreprise,
        statut=Offre.Statut.PROPOSEE,
    ).select_related("expedition").first()
    if offre is None:
        raise ToolError("Offre introuvable.")
    offre.statut = Offre.Statut.ACCEPTEE
    offre.save()
    return OffreSerializer(offre).data
