# PY-WEB
![alt text](image.png)
use vscode exaclidraw extension to see this...

## TransConnect

Run the Django project with `uv run python manage.py runserver`. The admin includes
an integrity dashboard at `/admin/health-check/`; expedition pages are available at
`/lister/`.

To create sample companies, vehicles, expeditions, and offers, run
`uv run python manage.py seed_demo`. Demo users have no usable password. Re-running
the command requires `--reset`, which deletes the existing demo accounts and their
related data before recreating them.

Use the **Gestion** menu to manage companies, vehicles, and offers. These pages
require an authenticated account; manage user accounts through Django admin.
Deleting a company also deletes its related vehicles, expeditions, and offers.
Vehicles linked to offers and accepted offers are protected from editing or deletion.

## API REST

The API is exposed under `/api/`:

| Resource | URL | Verbs |
| --- | --- | --- |
| Expeditions | `/api/expeditions/` | list, create, retrieve, update, partial update, destroy |
| Vehicles | `/api/vehicules/` | list, create, retrieve, update, partial update, destroy |
| Offers | `/api/offres/` | list, create, retrieve, update, partial update, destroy |
| Companies | `/api/entreprises/` | list, retrieve (read-only) |
| Expedition offers | `/api/expeditions/{id}/offres/` | GET |

Expedition filtering: `statut`, `ville_depart`, `ville_arrivee`, `entreprise`.
Expedition search: `reference`, `description`, `ville_depart`, `ville_arrivee`.
Expedition ordering: `date_souhaitee`, `poids_kg`, `created_at`.
Vehicle filtering/search/ordering: `type_vehicule`, `disponible`, `entreprise`;
`immatriculation`; `capacite_kg`, `created_at`.
Offer filtering/ordering: `expedition`, `statut`, `transporteur`;
`prix`, `delai_jours`, `date_proposition`.
Offer prices support three decimal places.
Company filtering/search: `type_entreprise`; `raison_sociale`, `matricule_fiscal`.
Filtering uses exact field matches (`ville_depart=Sfax` is not a partial,
case-insensitive match); `search=sfax` uses partial, case-insensitive search
across the configured search fields. Lists are paginated (5 items per page).

### Access matrix

| Resource | Read | Create | Update/delete |
| --- | --- | --- | --- |
| Expeditions | Any authenticated user | Shipper, assigned to their company | Owning shipper or admin |
| Vehicles | Any authenticated user | Carrier, assigned to their company | Owning carrier or admin |
| Offers | Admin: all; carrier: own; shipper: offers on own expeditions | Carrier, assigned to their company | Owning carrier or admin |
| Companies | Any authenticated user | Not exposed | Not exposed |

Authentication methods are JWT (`Bearer`), DRF Token (`Token`), session, and
Basic. DRF tokens are opaque, stored server-side, and do not expire by default;
JWTs are signed, self-contained, and use 15-minute access / one-day refresh
lifetimes. JWT payloads are encoded, not encrypted, so must not contain secrets.
401 means authentication is missing or invalid; 403 means the authenticated
user is not permitted to perform the action.

APIView requires explicit handlers for each HTTP method; ModelViewSet supplies
the standard CRUD actions and the router generates their routes. PUT replaces
the full resource and rejects missing required fields, while PATCH validates
only supplied fields. Model field validators and model `clean()` rules are
reused through `ModelCleanMixin`; API-only expedition checks (past dates and
identical cities) live in its serializer. Django forms/admin call `full_clean()`,
but DRF serializers do not call model `clean()` automatically.

Companies are read-only so account association and fiscal identity cannot be
changed through this API. Admin/shell validation can still be checked with
`Entreprise.full_clean()`.

Automated API outcomes (`ExpeditionsApp.test_api`):

| Check | Expected / observed |
| --- | --- |
| Filter companies by carrier type | 200; only carriers |
| Create a company through API | 405 |
| Create vehicle with zero capacity / invalid company type | 400 |
| Create offer with zero price/delay | 400 |
| Create offer as a shipper / create vehicle as carrier without an associated company | 403 |
| Create offer for unpublished expedition, unavailable/foreign vehicle, or incompatible load | 400 |
| Create valid offer (3-decimal TND price) | 201; status `proposee` |
| Submit duplicate offer for same carrier/expedition | 201, then 400 |
| Read nested offers for own expedition | 200; sorted by price |
| Anonymous API request / carrier creating expedition | 401 / 403 |
| Create expedition as shipper | 201; company set from authenticated account |
| Create expedition with same cities or past date | 400 |
| Authenticate/refresh JWT | 200 / 200 |
| Expedition list pagination and exact-filter vs search | page envelope; exact filter is case-sensitive, search is partial/case-insensitive |

Run all checks with `uv run python manage.py test`.

## Serveur MCP

The Jalon 3 server is exposed by Uvicorn from `config.asgi:application`:

```powershell
uv run uvicorn config.asgi:application --reload
```

| Primitive | Name | Access | Purpose |
| --- | --- | --- | --- |
| Tool | `rechercher_expeditions` | Public read-only | Search published expeditions |
| Resource | `transconnect://expeditions/{reference}` | Public | Read a published expedition and offer count |
| Prompt | `trajets_compatibles` | User-selected | Prepare a compatible-route request |
| Tool | `mes_vehicules` | Carrier | List the carrier's vehicles |
| Tool | `proposer_offre` | Carrier write | Create an offer server-side for the authenticated carrier |
| Tool | `changer_disponibilite` | Carrier write | Change only an owned vehicle |
| Tool | `publier_expedition` | Shipper write | Publish an expedition for the authenticated shipper |
| Tool | `mes_expeditions` | Shipper read-only | List owned expeditions |
| Tool | `offres_recues` | Shipper read-only | List offers for an owned expedition |
| Tool | `retirer_offre` | Carrier destructive | Withdraw an owned proposed offer |
| Tool | `accepter_offre` | Shipper destructive | Accept an offer owned by the shipper |
| Prompt | `comparer_offres` | User-selected | Compare offers without accepting |
| Resource | `transconnect://entreprises/moi` | Authenticated | Return the connected company |

MCP uses the existing SimpleJWT access token. No tool accepts `entreprise_id`;
the company is derived from the JWT subject. Owner-filtered tools use the
authenticated company in their database queries. DRF serializers and model
`clean()` rules remain the source of validation.

Verified behavior:

- MCP no-token POST: `401 Unauthorized`
- OAuth protected-resource discovery: `200`
- Authenticated Sahel connection: company and vehicles returned
- Accepted A2A quote: offer created for Sahel through `proposer_offre`
- MCP and Django REST share the same database and business rules

### MCP --cli examples

```powershell
npx @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --method tools/list
npx @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --method tools/call --tool-name rechercher_expeditions --tool-arg ville_depart=Sfax
npx @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --method tools/call --tool-name mes_vehicules
```

### MCP test tables

| Section | Action | Expected | Observed |
| --- | --- | --- | --- |
| IV | Connect and list Tools | One public search tool, read-only badge, field descriptions | Authenticated Inspector tools/list returned all registered tools and read-only annotations |
| IV | `ville_depart=Sfax` | Published expeditions from Sfax | Implemented with exact case-insensitive filtering |
| IV | `ville_depart=sfax` | Same result as Sfax | Implemented with `iexact` |
| IV | `poids_max_kg=-5` | Validation error before Python code runs | Pydantic `gt=0` schema constraint |
| IV | Past `date_max` | Empty list | Date range filter implemented |
| IV | Stop Uvicorn | Connection error | Server endpoint unavailable when stopped |
| V | Read published expedition | JSON plus `nombre_offres` | Implemented |
| V | Unknown reference | Resource not found error | Implemented |
| V | Execute carrier prompt | Prompt text contains supplied values | Implemented |
| VI | No Authorization header | 401 | Verified |
| VI | Refresh token instead of access token | 401 | SimpleJWT access-token verifier |
| VI | Carrier `mes_vehicules` | Only owned vehicles | Verified with Sahel |
| VI | Shipper `mes_vehicules` | Carrier-role error | Role guard implemented |
| VI | Valid `proposer_offre` | Offer created for authenticated carrier | Verified live |
| VI | Foreign vehicle | Readable clean() error | Model ownership validation |
| VI | `prix_tnd=0` | Readable validator error | `Offre.prix` validator |
| VI | Duplicate proposal | Duplicate proposal rejected | Unique constraint and model clean |
| VI | Browsable API offers | MCP-created offer is visible | Shared Django database |
| VII | Carrier changes foreign vehicle | `Vehicule introuvable` | Owned-object query |
| IX | Shipper B reads shipper A offers | `Expedition introuvable` | Owner-filtered live MCP check |
| IX | Carrier withdraws foreign offer | `Offre introuvable` | Owner and proposed-status filter |

### MCP architecture report

The REST API exposes platform resources to applications. MCP exposes selected
tools, resources, and prompts to assistants. Both share Django models, database
state, serializers, `clean()` rules, and JWT identity. MCP never accepts
`entreprise_id`; the server derives the company from the JWT subject.
`read_only_hint` and `destructive_hint` guide client confirmation, but do not
authorize operations or replace server-side authentication and ownership checks.

`read_only_hint` and `destructive_hint` are client hints, not authorization
mechanisms. The server enforces authentication and object ownership.

### API validation and security

- Model field validators and Django `clean()` rules are reused through `ModelCleanMixin`.
- The API defaults to authentication, and creation/modification/destructive actions
  enforce role and ownership permissions.
- The shipper or carrier company is derived from the authenticated account rather
  than accepted from the request body.
- Authentication supports JWT (`Bearer`), DRF Token (`Token`), session, and basic auth.
- JWT routes: `/api/auth/jwt/`, `/api/auth/jwt/refresh/`.
- Test accounts and real secrets must not be committed. Set `DJANGO_SECRET_KEY`
  in an ignored local `.env` file.

### Five-second demo

![Looping five-second TransConnect demo](media/transconnect-demo.gif)

[Download the MP4](media/transconnect-demo.mp4).
