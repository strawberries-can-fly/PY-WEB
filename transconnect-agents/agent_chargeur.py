"""Agent chargeur client A2A."""

import argparse
import asyncio
import os

import httpx
from dotenv import load_dotenv
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import (
    get_data_parts,
    get_message_text,
    new_data_message,
    new_text_message,
)
from a2a.types import Role, SendMessageRequest, TaskState

load_dotenv()


def afficher(evenement) -> None:
    if evenement.HasField("task"):
        print(
            f"  tache {evenement.task.id[:8]} creee : "
            f"{TaskState.Name(evenement.task.status.state)}"
        )
    elif evenement.HasField("status_update"):
        statut = evenement.status_update.status
        print(
            f"  {TaskState.Name(statut.state):28} "
            f"{get_message_text(statut.message, delimiter=' ')}"
        )
    elif evenement.HasField("artifact_update"):
        artefact = evenement.artifact_update.artifact
        print(
            f"  artefact « {artefact.name} » : "
            f"{get_data_parts(artefact.parts)[0]}"
        )


async def suivre(client, message):
    dernier = None
    async for evenement in client.send_message(
        SendMessageRequest(message=message)
    ):
        afficher(evenement)
        if evenement.HasField("status_update"):
            dernier = evenement.status_update
    return dernier


async def main(reference: str, budget: float, url_agent: str) -> None:
    cle = os.environ.get("AGENT_CLE")
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {cle}"} if cle else {},
        timeout=30,
    ) as http:
        carte = await A2ACardResolver(
            http,
            url_agent,
        ).get_agent_card()

    if "devis_transport" not in {skill.id for skill in carte.skills}:
        raise SystemExit(
            f"{carte.name} ne propose pas de devis de transport."
        )
    print(f"Agent contacte : {carte.name}")

    if cle:
        http = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {cle}"},
            timeout=30,
        )
        client = await create_client(
            carte,
            client_config=ClientConfig(
                streaming=True,
                httpx_client=http,
            ),
        )
    else:
        client = await create_client(
            carte,
            client_config=ClientConfig(streaming=True),
        )

    statut = await suivre(
        client,
        new_data_message(
            {"reference": reference},
            role=Role.ROLE_USER,
        ),
    )

    if (
        statut
        and statut.status.state == TaskState.TASK_STATE_INPUT_REQUIRED
    ):
        devis = get_data_parts(statut.status.message.parts)[0]
        prix = devis.get("prix_tnd")
        if (
            devis.get("reference") != reference
            or not isinstance(prix, (int, float))
            or prix <= 0
        ):
            raise SystemExit(
                f"Devis incoherent recu de {carte.name} : {devis}"
            )
        decision = "oui" if prix <= budget else "non"
        print(
            f"Decision du chargeur ({prix} TND, "
            f"budget {budget} TND) : {decision}"
        )
        await suivre(
            client,
            new_text_message(
                decision,
                role=Role.ROLE_USER,
                task_id=statut.task_id,
                context_id=statut.context_id,
            ),
        )
    await client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Agent chargeur TransConnect (client A2A)"
    )
    parser.add_argument("reference")
    parser.add_argument(
        "--budget",
        type=float,
        required=True,
    )
    parser.add_argument(
        "--agent",
        default="http://127.0.0.1:9101",
    )
    arguments = parser.parse_args()
    asyncio.run(
        main(
            arguments.reference,
            arguments.budget,
            arguments.agent,
        )
    )
