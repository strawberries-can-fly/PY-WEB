# TransConnect Jalon 3 and A2A Completion Log

Date: 2026-12-29

## Jalon 3 - MCP

Implemented on branch `jalon-3`:

- `config/mcp.py`
- `config/mcp_auth.py`
- `config/mcp_utils.py`
- ASGI routing in `config/asgi.py`
- MCP tools in all four application packages
- Public expedition search/resource/prompt
- JWT-authenticated carrier and shipper tools
- Server-side company and object ownership
- README test tables, CLI examples, and architecture report

Required MCP primitives:

- `rechercher_expeditions`
- `fiche_expedition`
- `trajets_compatibles`
- `mes_vehicules`
- `changer_disponibilite`
- `proposer_offre`
- `publier_expedition`
- `mes_expeditions`
- `offres_recues`
- `comparer_offres`
- `transconnect://entreprises/moi`
- `retirer_offre`
- Optional bonus `accepter_offre`

Verification:

- 69 Django tests pass
- Django system check passes
- No migration drift
- Uvicorn MCP session manager starts
- No-token MCP POST returns 401
- OAuth protected-resource discovery returns 200
- Authenticated MCP connection reads Sahel's company and vehicles
- MCP offer creation uses the authenticated carrier
- Shipper B cannot read shipper A expedition offers

Commit:

- `febf029` - Jalon 3 MCP implementation

## A2A

The separate project is implemented on branch `jalon-4-a2a` in
`transconnect-agents/`.

Implemented:

- Transport carrier agent
- Shipper agent
- Secured Bearer middleware
- Deployed transport and shipper cards
- MCP refresh-token integration
- Quote validation
- Multi-carrier bid agent
- `.env.example` and credential ignores
- `demande.json`
- Five terminal captures
- Answers to all workshop questions

Live evidence:

- Carrier card: HTTP 200
- `/a2a` without key: HTTP 401
- Accepted quote: completed with offer artifact
- Duplicate quote: failed
- Unknown expedition: rejected
- Too-small fleet: rejected
- Two-carrier bid: cheapest valid carrier selected
- No-budget bid: no carrier retained

Credential note:

- `.env` and `login.json` are ignored.
- No refresh token or agent key is committed.
