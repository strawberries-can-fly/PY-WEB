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
