"""Connexion authentifiee de l'agent MCP TransConnect."""

import os
from contextlib import asynccontextmanager

import httpx2
from dotenv import load_dotenv
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

load_dotenv()
URL_TRANSCONNECT = os.environ.get(
    "TRANSCONNECT_URL",
    "http://127.0.0.1:8000",
)


async def jeton_acces() -> str:
    async with httpx2.AsyncClient() as http:
        reponse = await http.post(
            f"{URL_TRANSCONNECT}/api/auth/jwt/refresh/",
            json={"refresh": os.environ["TRANSCONNECT_REFRESH_TOKEN"]},
        )
        reponse.raise_for_status()
        return reponse.json()["access"]


@asynccontextmanager
async def connexion_mcp():
    jeton = await jeton_acces()
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {jeton}"}
    ) as http:
        async with Client(
            streamable_http_client(
                f"{URL_TRANSCONNECT}/mcp",
                http_client=http,
            )
        ) as mcp:
            yield mcp
