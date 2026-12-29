"""Agent A2A d'une entreprise de transport."""

import json
import os
import re

import httpx2
import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from a2a.helpers import (
    get_data_parts,
    new_data_part,
    new_task_from_user_message,
    new_text_part,
)
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    SecurityRequirement,
    SecurityScheme,
    StringList,
)
from mcp.shared.exceptions import MCPError

from transconnect import connexion_mcp

NOM = os.environ.get("AGENT_NOM", "Sahel Transport")
PORT = int(os.environ.get("AGENT_PORT", "9101"))
URL = f"http://127.0.0.1:{PORT}"
TARIF_FIXE_TND = float(os.environ.get("AGENT_TARIF_FIXE", "80"))
TARIF_KG_TND = float(os.environ.get("AGENT_TARIF_KG", "0.09"))
DELAI_JOURS = 2
CLE_AGENT = os.environ.get("AGENT_CLE")

CARTE = AgentCard(
    name=f"Agent {NOM}",
    description=(
        f"Agent de l'entreprise {NOM} (TransConnect) : "
        "etablit des devis de transport et depose les offres acceptees."
    ),
    version="1.0.0",
    supported_interfaces=[
        AgentInterface(
            protocol_binding="JSONRPC",
            protocol_version="1.0",
            url=f"{URL}/a2a",
        )
    ],
    capabilities=AgentCapabilities(streaming=True),
    security_schemes={
        "cle_agent": SecurityScheme(
            http_auth_security_scheme=HTTPAuthSecurityScheme(
                scheme="bearer",
                description="Cle remise par le transporteur aux partenaires.",
            )
        )
    } if CLE_AGENT else {},
    security_requirements=[
        SecurityRequirement(schemes={"cle_agent": StringList()})
    ] if CLE_AGENT else [],
    default_input_modes=["application/json", "text/plain"],
    default_output_modes=["application/json", "text/plain"],
    skills=[
        AgentSkill(
            id="devis_transport",
            name="Devis de transport",
            description=(
                "Etudie une expedition publiee sur TransConnect "
                '({"reference": "..."}), propose un devis, '
                "puis depose l'offre si le chargeur l'accepte."
            ),
            tags=["transport", "devis", "transconnect"],
            examples=['{"reference": "EXP-26-00001"}'],
        )
    ],
)


def lire_reference(context: RequestContext) -> str | None:
    for donnees in get_data_parts(context.message.parts):
        if isinstance(donnees, dict) and "reference" in donnees:
            return str(donnees["reference"])
    trouve = re.search(r"EXP-\d{2}-\d{5}", context.get_user_input())
    return trouve.group() if trouve else None


def calculer_devis(expedition: dict, vehicules: list[dict]) -> dict | None:
    poids = float(expedition["poids_kg"])
    adaptes = [
        vehicule
        for vehicule in vehicules
        if vehicule["disponible"]
        and float(vehicule["capacite_kg"]) >= poids
    ]
    if not adaptes:
        return None
    vehicule = min(adaptes, key=lambda item: float(item["capacite_kg"]))
    return {
        "reference": expedition["reference"],
        "trajet": (
            f"{expedition['ville_depart']} "
            f"→ {expedition['ville_arrivee']}"
        ),
        "vehicule_id": vehicule["id"],
        "immatriculation": vehicule["immatriculation"],
        "prix_tnd": round(
            TARIF_FIXE_TND + TARIF_KG_TND * poids,
            2,
        ),
        "delai_jours": DELAI_JOURS,
    }


class TransporteurExecutor(AgentExecutor):
    def __init__(self) -> None:
        self.devis_en_attente: dict[str, dict] = {}

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        try:
            await self.traiter(context, event_queue)
        except httpx2.HTTPError:
            tache = TaskUpdater(
                event_queue,
                context.task_id,
                context.context_id,
            )
            await tache.failed(
                tache.new_agent_message(
                    parts=[
                        new_text_part(
                            "TransConnect est injoignable, reessayez plus tard."
                        )
                    ]
                )
            )

    async def traiter(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        if context.current_task is None:
            await event_queue.enqueue_event(
                new_task_from_user_message(context.message)
            )

        tache = TaskUpdater(
            event_queue,
            context.task_id,
            context.context_id,
        )

        def message(texte, donnees=None):
            parts = [new_text_part(texte)]
            if donnees:
                parts.append(new_data_part(donnees))
            return tache.new_agent_message(parts=parts)

        devis = self.devis_en_attente.pop(context.task_id, None)
        if devis is not None:
            reponse = context.get_user_input().strip().lower()
            if reponse not in ("oui", "accepte"):
                await tache.cancel(
                    message("Devis refuse : aucune offre deposee.")
                )
                return

            await tache.start_work(
                message("Depot de l'offre sur TransConnect...")
            )
            async with connexion_mcp() as mcp:
                resultat = await mcp.call_tool(
                    "proposer_offre",
                    {
                        "reference": devis["reference"],
                        "vehicule_id": int(devis["vehicule_id"]),
                        "prix_tnd": devis["prix_tnd"],
                        "delai_jours": devis["delai_jours"],
                    },
                )
            if resultat.is_error:
                await tache.failed(message(resultat.content[0].text))
                return
            offre = json.loads(resultat.content[0].text)
            await tache.add_artifact(
                [new_data_part(offre)],
                name="offre",
            )
            await tache.complete(
                message(
                    f"Offre deposee sur TransConnect pour "
                    f"{devis['reference']}."
                )
            )
            return

        reference = lire_reference(context)
        if reference is None:
            await tache.reject(
                message(
                    "Indiquez une reference d'expedition, "
                    'ex. {"reference": "EXP-26-00001"}.'
                )
            )
            return

        await tache.start_work(
            message(f"Etude de l'expedition {reference}...")
        )
        async with connexion_mcp() as mcp:
            try:
                fiche = await mcp.read_resource(
                    f"transconnect://expeditions/{reference}"
                )
            except MCPError as erreur:
                await tache.reject(message(str(erreur)))
                return
            expedition = json.loads(fiche.contents[0].text)
            vehicules = (
                await mcp.call_tool("mes_vehicules", {})
            ).structured_content["result"]

        devis = calculer_devis(expedition, vehicules)
        if devis is None:
            await tache.reject(
                message(
                    f"Aucun vehicule disponible pour "
                    f"{expedition['poids_kg']} kg."
                )
            )
            return

        self.devis_en_attente[context.task_id] = devis
        await tache.requires_input(
            message(
                f"Devis {NOM} : {devis['prix_tnd']} TND, "
                f"livraison en {devis['delai_jours']} jours "
                f"({devis['immatriculation']}). "
                "Acceptez-vous ? (oui/non)",
                devis,
            )
        )

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        self.devis_en_attente.pop(context.task_id, None)
        await TaskUpdater(
            event_queue,
            context.task_id,
            context.context_id,
        ).cancel()


class VerifierCle(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        protege = request.url.path.startswith("/a2a")
        cle = request.headers.get("authorization")
        if (
            CLE_AGENT
            and protege
            and cle != f"Bearer {CLE_AGENT}"
        ):
            return JSONResponse(
                {"detail": "Cle d'agent absente ou invalide."},
                status_code=401,
            )
        return await call_next(request)


gestionnaire = DefaultRequestHandler(
    agent_executor=TransporteurExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=CARTE,
)

app = Starlette(
    routes=[
        *create_agent_card_routes(CARTE),
        *create_jsonrpc_routes(gestionnaire, rpc_url="/a2a"),
    ],
    middleware=[Middleware(VerifierCle)],
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
