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
Company filtering/search: `type_entreprise`; `raison_sociale`, `matricule_fiscal`.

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
