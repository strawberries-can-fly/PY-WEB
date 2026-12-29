# TransConnect A2A agents

This is a separate project. It contains a carrier agent, a shipper agent, and
a multi-carrier bidding agent.

## Install

```powershell
cd transconnect-agents
uv sync
```

Copy `.env.example` to `.env` and keep both `.env` and `login.json` out of Git.
Create a JWT refresh token for the carrier account through
`POST /api/auth/jwt/` and put the refresh token in
`TRANSCONNECT_REFRESH_TOKEN`.

## Run

Terminal 1, in the Django project:

```powershell
uv run uvicorn config.asgi:application --port 8000
```

Terminal 2:

```powershell
cd transconnect-agents
uv run python agent_transporteur.py
```

Terminal 3:

```powershell
cd transconnect-agents
uv run python agent_chargeur.py EXP-26-00008 --budget 900
```

Second carrier:

```powershell
$env:AGENT_NOM="Cap Bon Logistique"
$env:AGENT_PORT="9102"
$env:AGENT_TARIF_KG="0.08"
$env:TRANSCONNECT_REFRESH_TOKEN="<capbon refresh token>"
uv run python agent_transporteur.py
```

Multi-carrier bid:

```powershell
uv run python agent_chargeur_multi.py EXP-26-00009 --budget 900 `
  --agents http://127.0.0.1:9101 http://127.0.0.1:9102
```

## Security questions

1. The agent card must remain public so clients can discover the agent name,
   protocol, skills, and authentication scheme before sending a request.
2. A shared Bearer key does not identify an individual shipper. It authenticates
   the caller as a partner. Per-shipper identity would require separate
   credentials or signed OAuth/OIDC tokens, and authorization in the agent.
3. The middleware verifies the key before the A2A SDK executes JSON-RPC routing,
   which prevents invalid requests from reaching task handling and applies the
   check to every `/a2a` operation.

## Part 1 understanding questions

1. The transport agent receives only the JWT refresh/access token for the
   transporter's account. The password is used once by the operator to obtain
   the JWT pair and is never sent to or stored by the agent process.
2. In-memory `devis_en_attente` is lost when the transport agent restarts. A task
   remains only with a persistent task store and saved pending quote metadata.
3. Replace `lire_reference()` with text/NLP extraction, validate the returned
   reference against `EXP-\d{2}-\d{5}`, and keep the same A2A protocol.
4. If Django becomes unavailable while the agent deposits an offer, the MCP call
   fails and the transport task ends `TASK_STATE_FAILED` through the
   `httpx2.HTTPError`/tool-error handling.

## A2A JSON-RPC capture

`demande.json` contains the structured request for
`EXP-26-00006`. Send it with:

```powershell
curl.exe -X POST http://127.0.0.1:9101/a2a `
  -H "Content-Type: application/json" `
  -H "A2A-Version: 1.0" `
  --data-binary "@demande.json"
```

## Live verification

- Carrier agent card: `200`
- `/a2a` without Bearer key: `401`
- `/a2a` with the configured key: accepted
- Accepted quote for `EXP-26-00008`: completed with an offer artifact
- Multi-bid `EXP-26-00009`, budget 900: Sahel 755 TND, Cap Bon 680 TND,
  Sahel canceled, Cap Bon completed
- No-budget `EXP-26-00010`, budget 100: both bids exceeded budget,
  both tasks canceled, no carrier retained

## Five required terminal captures

| Scenario | Final state | Capture |
| --- | --- | --- |
| Accepted quote | Completed with offer artifact | [accepted](captures-accepted.txt) |
| Quote above budget | Canceled | [too expensive](captures-too-expensive.txt) |
| Same expedition twice | Failed duplicate proposal | [duplicate](captures-duplicate.txt) |
| Unknown expedition | Rejected | [unknown](captures-unknown.txt) |
| Fleet too small | Rejected | [small fleet](captures-small-fleet.txt) |
