"""Appel d'offres A2A a plusieurs transporteurs."""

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


async def demander_devis(url: str, reference: str):
    cle = os.environ.get("AGENT_CLE")
    http = httpx.AsyncClient(
        headers={"Authorization": f"Bearer {cle}"} if cle else {},
        timeout=30,
    )
    try:
        carte = await A2ACardResolver(
            http,
            url,
        ).get_agent_card()
    except Exception as error:
        await http.aclose()
        return {
            "url": url,
            "carte": None,
            "erreur": str(error),
        }

    if "devis_transport" not in {skill.id for skill in carte.skills}:
        await http.aclose()
        return {
            "url": url,
            "carte": carte,
            "erreur": "Competence devis_transport absente.",
        }

    client = await create_client(
        carte,
        client_config=ClientConfig(
            streaming=True,
            httpx_client=http,
        ),
    )
    dernier = None
    evenements = []
    async for evenement in client.send_message(
        SendMessageRequest(
            message=new_data_message(
                {"reference": reference},
                role=Role.ROLE_USER,
            )
        )
    ):
        if evenement.HasField("status_update"):
            dernier = evenement.status_update
            evenements.append(
                get_message_text(
                    dernier.status.message,
                    delimiter=" ",
                )
            )

    if (
        dernier is None
        or dernier.status.state != TaskState.TASK_STATE_INPUT_REQUIRED
    ):
        await client.close()
        return {
            "url": url,
            "carte": carte,
            "erreur": "; ".join(evenements) or "Devis non propose.",
        }

    try:
        devis = get_data_parts(
            dernier.status.message.parts
        )[0]
    except (IndexError, KeyError):
        await client.close()
        return {
            "url": url,
            "carte": carte,
            "erreur": "Devis structure absent.",
        }

    prix = devis.get("prix_tnd")
    if (
        devis.get("reference") != reference
        or not isinstance(prix, (int, float))
        or prix <= 0
    ):
        await client.close()
        return {
            "url": url,
            "carte": carte,
            "erreur": "Devis incoherent.",
        }

    return {
        "url": url,
        "carte": carte,
        "client": client,
        "dernier": dernier,
        "devis": devis,
        "erreur": None,
    }


async def repondre(offre: dict, decision: str) -> str:
    dernier = None
    async for evenement in offre["client"].send_message(
        SendMessageRequest(
            message=new_text_message(
                decision,
                role=Role.ROLE_USER,
                task_id=offre["dernier"].task_id,
                context_id=offre["dernier"].context_id,
            )
        )
    ):
        if evenement.HasField("status_update"):
            dernier = evenement.status_update
    await offre["client"].close()
    if dernier is None:
        return "TASK_STATE_UNKNOWN"
    return TaskState.Name(dernier.status.state)


async def main(reference: str, budget: float, urls: list[str]) -> None:
    print(
        f"Appel d'offres pour {reference} "
        f"(budget {budget:.1f} TND) :"
    )
    resultats = await asyncio.gather(
        *[
            demander_devis(url, reference)
            for url in urls
        ]
    )

    valides = [
        resultat
        for resultat in resultats
        if resultat["erreur"] is None
    ]
    retenu = None
    for resultat in resultats:
        if resultat["erreur"]:
            nom = (
                resultat["carte"].name
                if resultat["carte"] is not None
                else resultat["url"]
            )
            print(f"  {nom} : rejet - {resultat['erreur']}")
            continue
        nom = resultat["carte"].name
        devis = resultat["devis"]
        print(
            f"  {nom} : {devis['prix_tnd']} TND "
            f"en {devis['delai_jours']} jours"
        )

    candidats = [
        resultat
        for resultat in valides
        if resultat["devis"]["prix_tnd"] <= budget
    ]
    if candidats:
        retenu = min(
            candidats,
            key=lambda resultat: resultat["devis"]["prix_tnd"],
        )

    for resultat in valides:
        if resultat is retenu:
            continue
        nom = resultat["carte"].name
        decision = "non"
        etat = await repondre(resultat, decision)
        print(f"  {nom} -> {decision} : {etat}")

    if retenu is not None:
        nom = retenu["carte"].name
        etat = await repondre(retenu, "oui")
        print(f"  {nom} -> oui : {etat}")
        print(f"Retenu : {nom}")
    else:
        print("Retenu : aucun transporteur dans le budget")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Appel d'offres A2A TransConnect"
    )
    parser.add_argument("reference")
    parser.add_argument("--budget", type=float, required=True)
    parser.add_argument(
        "--agents",
        nargs="+",
        required=True,
    )
    arguments = parser.parse_args()
    asyncio.run(
        main(
            arguments.reference,
            arguments.budget,
            arguments.agents,
        )
    )
