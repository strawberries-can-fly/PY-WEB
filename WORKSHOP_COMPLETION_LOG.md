# TransConnect Workshop Completion Log

Date: 2026-12-29

## Scope

This log records the remaining Jalon 3 MCP work and the two A2A workshop parts.

## Jalon 3 - MCP server

Implemented:

- `config/mcp.py`
- `config/mcp_auth.py`
- `config/mcp_utils.py`
- MCP ASGI routing in `config/asgi.py`
- `ExpeditionsApp/mcp_tools.py`
- `VehiculesApp/mcp_tools.py`
- `OffresApp/mcp_tools.py`
- `EntreprisesApp/mcp_tools.py`
- MCP and Uvicorn dependencies

Public tools/resources/prompts:

- `rechercher_expeditions`
- `fiche_expedition`
- `trajets_compatibles`

Carrier tools:

- `mes_vehicules`
- `changer_disponibilite`
- `proposer_offre`
- `retirer_offre`

Shipper tools/resources/prompts:

- `publier_expedition`
- `mes_expeditions`
- `offres_recues`
- `accepter_offre`
- `comparer_offres`
- `transconnect://entreprises/moi`

Verification:

- Django system check: no issues
- Django test suite: 69 tests passed
- Uvicorn MCP session manager started successfully
- No-token MCP POST: 401
- OAuth protected-resource discovery: 200
- Authenticated Sahel MCP connection: company and vehicles returned
- Live accepted A2A quote: offer `755.000 TND` created in Django

## MCP implementation fix

The live A2A flow found that `OffreSerializer` declares `transporteur` read-only.
The MCP function initially passed `transporteur` in input data, but DRF ignored
the readonly field. The MCP adapter now supplies the authenticated carrier with
`serializer.save(transporteur=entreprise)`, preserving server-side ownership.

## A2A project

Created `transconnect-agents/` with a separate `uv` environment and dependencies:

- `a2a-sdk[http-server]>=1.4,<2`
- `mcp>=2.3,<3`
- `python-dotenv`
- `uvicorn`

Files:

- `transconnect.py`
- `test_connexion.py`
- `agent_transporteur.py`
- `agent_chargeur.py`
- `agent_chargeur_multi.py`
- `.env.example`
- `README.md`
- `.gitignore`

Credentials in `.env` and `login.json` are ignored and were not committed.

## A2A verification

- Agent card: HTTP 200
- `/a2a` without key: HTTP 401
- `/a2a` with configured partner key: accepted
- Sahel quote for expedition `EXP-26-00008`: 755 TND, accepted, completed,
  offer artifact returned
- Cap Bon quote for expedition `EXP-26-00009`: 680 TND
- Sahel quote for the same expedition: 755 TND
- Multi-agent result: Sahel canceled, Cap Bon completed and selected
- No-budget result for `EXP-26-00010`: Sahel 530 TND, Cap Bon 480 TND,
  both canceled, no carrier retained

## Architecture report

1. The REST API is the state-changing platform interface and owns validation,
   JWT authentication, and authorization. MCP exposes selected platform actions
   and resources to an assistant through a tool protocol. A2A coordinates
   independent carrier and shipper agents. MCP and REST share Django models,
   database state, serializers, and rules; A2A messages exchange task and quote
   data between agents.
2. No tool accepts `entreprise_id` because the JWT subject identifies the
   current account and server code resolves its company. This prevents an
   assistant or agent from choosing another company's identity.
3. Read-only and destructive hints guide client confirmation behavior only.
   Server authentication and object filtering enforce the real authorization
   decisions.
4. An expedition description can contain prompt-injection text when included in
   an assistant context. TransConnect limits damage with data-structured MCP
   arguments, model/serializer validation, JWT-derived identity, owner filtering,
   and no automatic offer acceptance unless the user or independent shipper
   logic confirms it.
