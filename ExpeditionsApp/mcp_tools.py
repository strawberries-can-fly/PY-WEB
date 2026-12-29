from datetime import date
from typing import Annotated

from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from config.mcp import mcp
from config.mcp_auth import entreprise_courante
from config.mcp_utils import enregistrer
from .models import Expedition
from .serializers import ExpeditionSerializer


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def rechercher_expeditions(
    ville_depart: Annotated[str | None, Field(description="Ville de depart, ex. Sfax")] = None,
    ville_arrivee: Annotated[str | None, Field(description="Ville d'arrivee, ex. Tunis")] = None,
    date_min: Annotated[date | None, Field(description="Date souhaitee au plus tot (AAAA-MM-JJ)")] = None,
    date_max: Annotated[date | None, Field(description="Date souhaitee au plus tard (AAAA-MM-JJ)")] = None,
    poids_max_kg: Annotated[float | None, Field(description="Poids maximal transportable, en kg", gt=0)] = None,
) -> list[dict]:
    """Recherche les expeditions publiees, au plus 20, triees par date souhaitee."""
    qs = Expedition.objects.filter(statut=Expedition.Statut.PUBLIEE).order_by("date_souhaitee")
    if ville_depart:
        qs = qs.filter(ville_depart__iexact=ville_depart)
    if ville_arrivee:
        qs = qs.filter(ville_arrivee__iexact=ville_arrivee)
    if date_min:
        qs = qs.filter(date_souhaitee__gte=date_min)
    if date_max:
        qs = qs.filter(date_souhaitee__lte=date_max)
    if poids_max_kg is not None:
        qs = qs.filter(poids_kg__lte=poids_max_kg)
    return ExpeditionSerializer(qs[:20], many=True).data


@mcp.resource(
    "transconnect://expeditions/{reference}",
    mime_type="application/json",
)
def fiche_expedition(reference: str) -> dict:
    """Fiche d'une expedition publiee, avec le nombre d'offres deja recues."""
    expedition = Expedition.objects.filter(
        reference=reference,
        statut=Expedition.Statut.PUBLIEE,
    ).first()
    if expedition is None:
        raise ResourceNotFoundError(f"Aucune expedition publiee {reference}.")
    data = ExpeditionSerializer(expedition).data
    data["nombre_offres"] = expedition.offres.count()
    return data


@mcp.prompt(title="Trajets compatibles avec mon vehicule")
def trajets_compatibles(ville_depart: str, immatriculation: str) -> str:
    """Prepare une demande de trajets compatibles pour un transporteur."""
    return (
        f"Je suis transporteur sur TransConnect. Trouve-moi les expeditions au depart de "
        f"{ville_depart} cette semaine, compatibles avec mon vehicule {immatriculation}. "
        f"Utilise mes_vehicules pour connaitre sa capacite, puis rechercher_expeditions. "
        f"Presente les resultats dans un tableau (reference, trajet, poids, date) "
        f"et ne propose aucune offre sans ma confirmation."
    )


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
def publier_expedition(
    ville_depart: Annotated[str, Field(description="Ville de depart")],
    ville_arrivee: Annotated[str, Field(description="Ville d'arrivee")],
    poids_kg: Annotated[float, Field(description="Poids de la cargaison en kg", gt=0)],
    date_souhaitee: Annotated[date, Field(description="Date souhaitee (AAAA-MM-JJ)")],
    description: Annotated[str, Field(description="Description de l'expedition")] = "",
) -> dict:
    """Publie une expedition au nom de l'entreprise chargeur connectee."""
    entreprise = entreprise_courante("chargeur")
    serializer = ExpeditionSerializer(
        data={
            "ville_depart": ville_depart,
            "ville_arrivee": ville_arrivee,
            "poids_kg": poids_kg,
            "date_souhaitee": date_souhaitee,
            "description": description,
            "statut": Expedition.Statut.PUBLIEE,
        },
        context={},
    )
    return enregistrer(serializer, entreprise=entreprise)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def mes_expeditions(
    statut: Annotated[
        str | None,
        Field(description="Statut: publiee, attribuee, en_cours, livree ou annulee"),
    ] = None,
) -> list[dict]:
    """Liste les expeditions de l'entreprise chargeur connectee."""
    entreprise = entreprise_courante("chargeur")
    qs = Expedition.objects.filter(entreprise=entreprise).order_by("-created_at")
    if statut:
        qs = qs.filter(statut=statut)
    return ExpeditionSerializer(qs, many=True).data


@mcp.prompt(title="Comparer les offres d'une expedition")
def comparer_offres(reference: str) -> str:
    """Prepare une comparaison sans accepter automatiquement une offre."""
    return (
        f"Compare les offres recues pour l'expedition {reference} avec offres_recues. "
        f"Presente prix en TND, delai, type de vehicule et transporteur. "
        f"Recommande la meilleure offre selon prix et delai, sans accepter aucune offre."
    )
