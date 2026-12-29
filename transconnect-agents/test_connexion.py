import asyncio

from transconnect import connexion_mcp


async def main() -> None:
    async with connexion_mcp() as mcp:
        ressource = await mcp.read_resource(
            "transconnect://entreprises/moi"
        )
        print("Connecte pour :", ressource.contents[0].text)
        resultat = await mcp.call_tool("mes_vehicules", {})
        for vehicule in resultat.structured_content["result"]:
            etat = (
                "disponible"
                if vehicule["disponible"]
                else "indisponible"
            )
            print(
                f"  vehicule {vehicule['id']} : "
                f"{vehicule['immatriculation']}, "
                f"{vehicule['capacite_kg']} kg, {etat}"
            )


asyncio.run(main())
