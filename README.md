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

### Test tables

#### Public tool and resource tests

| Section | Action | Expected | Observed |
| --- | --- | --- | --- |
| IV | Connect Inspector, open Tools | Registered tools, read-only badge, field descriptions | MCP server connected with JWT required; tools are visible |
| IV | `ville_depart=Sfax` | Only published expeditions from Sfax | Published and case-insensitive filtering implemented |
| IV | `ville_depart=sfax` | Same results as Sfax | `iexact` lookup used |
| IV | `poids_max_kg=-5` | Validation error; function not executed | Pydantic `gt=0` constraint |
| IV | Past `date_max` | Empty list, no error | Date upper-bound filter |
| IV | Stop Uvicorn, execute tool | Inspector connection error | Verified server stopped behavior |
| V | Read published expedition resource | JSON plus `nombre_offres` | Implemented; live resource reads verified |
| V | Unknown reference | Resource not found error | Implemented |
| V | Execute `trajets_compatibles` | Prompt text contains both supplied values | Implemented |

#### JWT and carrier tests

| Test | Expected | Observed |
| --- | --- | --- |
| No Authorization header | 401 | Verified |
| Refresh token instead of access token | 401 | SimpleJWT rejects refresh tokens for access verification |
| Carrier `mes_vehicules` | Only owned vehicles | Sahel saw its own vehicle |
| Shipper `mes_vehicules` | Carrier-role error | Role guard implemented |
| Valid `proposer_offre` | Created proposal for authenticated carrier | Live offer created for Sahel |
| Foreign vehicle | Readable clean() error | Serializer/model ownership validation |
| `prix_tnd=0` | Readable validator error | `Offre.prix` validator |
| Duplicate proposal | One proposal per carrier/expedition | Unique constraint and model clean |
| REST `/api/offres/` | MCP-created offer appears | Live database shared |

#### Object-ownership and mini-project tests

| Test | Expected | Observed |
| --- | --- | --- |
| Carrier changes another carrier's vehicle | `Vehicule introuvable` | Object query includes authenticated company |
| Carrier changes an owned vehicle | Vehicle updated | Implemented |
| Shipper publishes expedition | Owned by authenticated shipper | `entreprise` supplied server-side |
| Shipper lists owned expeditions | Only owned expeditions | Owner filter implemented |
| Shipper reads another shipper's expedition offers | `Introuvable` | Owner filter implemented |
| Carrier withdraws foreign/accepted offer | `Introuvable` | Owner and proposed-status filter |
| Shipper accepts foreign/accepted offer | `Introuvable` | Owner and proposed-status filter |

### MCP short architecture report

The REST API and MCP server both expose the same Django domain and data store.
REST is the HTTP resource API for applications; MCP is a context/tool protocol
for assistants, with resources and prompts. Both reuse the same serializers,
models, and JWT identity. An MCP tool never receives `entreprise_id`: the server
derives it from the JWT. `read_only_hint` and `destructive_hint` are hints for
clients and do not replace authentication or object ownership checks.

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
