
## Entrée 2026-10-06 (5) — Part 2 : contraintes et règles métier
- Outil IA utilisé : Claude
- Prompt : « continue plz » avec le PDF de la Part 2 joint (contraintes de champs, section III ; règles métier, section IV).
- Sortie obtenue (résumé) : Nouvelle version des 4 `models.py` : formats `AAuserNN` et `EXP-AA-NNNNN` générés dans `save()`, validateur gmail.com, regex du matricule fiscal, adresse ≥ 20 caractères, validateurs > 0 / ≥ 1, `CheckConstraint` en base, règles métier 1 à 7 dans `clean()` / `save()`, cascade à l'acceptation, et `OffresApp/tests.py` (19 tests).
- Écarts identifiés vs cahier des charges :
  - La Part 1 générait `user_id` via `default=` ; le nouveau format exige un compteur annuel (donc une requête). Gardé en `default=`, cela recréerait le bug de l'entrée (3) : la génération est déplacée dans `save()`.
  - La regex du matricule autorise la lettre `E` pour le code TVA, alors que le texte de l'énoncé ne liste que A, B, D, N, P. J'ai conservé la regex fournie telle quelle.
  - La règle 7 donne des capacités « indicatives » : interprétées comme des plafonds de poids par gabarit (camionnette 1500 kg, fourgon 3500, camion porteur 19000, semi-remorque 26000), sans plancher.
- Correction apportée et justification :
  - Validateurs de champs (`MinValueValidator`, `RegexValidator`, `MinLengthValidator`) + `CheckConstraint` en base pour prix, délai, poids et capacité : double protection (formulaires et base).
  - Les validateurs ne tournent que dans `full_clean()` : `save()` appelle donc `full_clean()` pour que les règles s'appliquent aussi hors formulaires (limite : `bulk_create` et `update()` les contournent).
  - Règles 3 et 6 appliquées seulement à la création (`_state.adding`), sinon l'acceptation d'une offre (expédition déjà « attribuée ») serait bloquée.
  - Règle 4 : contrôle dans `clean()` + `UniqueConstraint` partielle (statut = proposee) comme filet de sécurité en base.
  - Règle 5 : cascade dans `save()` sous `transaction.atomic()` ; acceptation refusée si l'expédition n'est plus « publiée », ce qui garantit une seule offre acceptée par expédition.
  - Normalisation du matricule (sans séparateurs, majuscules) pour que deux formats du même matricule soient détectés comme doublons.
  - Vérification : 19 tests passent (`uv run manage.py test OffresApp`).

## Entrée 2026-10-18 — Revue finale et durcissement des règles métier
- Vérifications : lecture complète du cahier des charges, revue des cinq modèles et des migrations, puis exécution de la suite Django.
- Écarts identifiés :
  - `Utilisateur.save()` vérifiait le suffixe `@gmail.com`, mais ne lançait pas les autres validateurs de `EmailField` ; un email mal formé pouvait donc passer par une sauvegarde directe.
  - Certaines règles métier lisaient des objets liés déjà en cache, et pouvaient donc se baser sur un ancien statut d'expédition, une ancienne disponibilité de véhicule ou un ancien type d'entreprise.
  - La cascade séquentielle garantissait une seule offre acceptée, mais aucune contrainte de base ne protégeait cette règle en cas d'écritures concurrentes.
- Corrections apportées :
  - `Utilisateur.save()` génère l'identifiant puis appelle `full_clean()` avant l'écriture, comme les autres modèles.
  - Les validations concernées relisent les valeurs actuelles depuis la base.
  - Ajout d'une contrainte unique conditionnelle sur les offres acceptées par expédition et de sa migration.
  - Ajout de six tests de régression couvrant ces cas.
- Vérification finale : 25 tests passent avec `uv run python manage.py test`, `uv run python manage.py check` ne signale aucun problème et `uv run python manage.py makemigrations --check --dry-run` ne détecte aucun écart.

## Entrée 2026-12-01 — Jalon 2 : API REST et sécurisation
- Outil IA utilisé : Copilot SDK dans VS Code
- Prompt : « read the pdfs and follow through and finish the work make sure todo evrything as told in the pdfs »
- Sortie obtenue (résumé) : Ajout de l'API DRF sur les ressources Expedition, Vehicule, Offre et Entreprise, du filtrage/recherche/tri/pagination, de la route imbriquée des offres, des permissions, de l'authentification Token/Session/Basic/JWT et de la documentation README.
- Travail antérieur conservé : les modèles, leurs validations, la migration conditionnelle des offres acceptées et les pages CRUD du Jalon 1 étaient déjà présents. L'API réutilise `clean()` via `ModelCleanMixin` au lieu de recopier les règles métier.
- Revue de conformité et corrections : la lecture initiale a révélé que le Jalon 1 ne devait pas être modifié pour recevoir l'API ; l'API reste sur `jalon-2`. La revue de la matrice des droits a corrigé l'accès en lecture aux expéditions/véhicules (tout utilisateur authentifié) et la lecture d'offres par le chargeur propriétaire de l'expédition. Les rôles sans entreprise associée sont refusés à la création au lieu de provoquer une erreur serveur.
- Écart supplémentaire trouvé pendant la seconde revue du PDF : le champ `Offre.prix` n'acceptait que deux décimales alors que l'atelier exige trois ; passage à trois décimales avec migration `OffresApp.0003_alter_offre_prix` et test API avec un prix à trois décimales.
- Sécurité : l'entreprise du chargeur/transporteur est déduite du compte authentifié ; les serializers ne permettent pas au client de la remplacer. Les listes d'offres sont limitées selon le rôle et la propriété. Aucun mot de passe de démonstration ni secret de production n'est ajouté au dépôt.
- Documentation : ajout des endpoints, filtres, pagination, matrice des droits, différence filtre exact/recherche partielle, comparaison Token/JWT et explications APIView/ModelViewSet, PUT/PATCH et validation modèle/serializer dans `README.md`.
- Tests ajoutés : couverture des statuts 401/403/405, affectation serveur de l'entreprise, validations de véhicules/offres, doublons, endpoint imbriqué, lecture par propriétaire, JWT/renouvellement, pagination et recherche.
- Vérification après revue : 69 tests passent avec `uv run python manage.py test`; `uv run python manage.py check` ne signale aucun problème et `uv run python manage.py makemigrations --check --dry-run` ne détecte aucun écart.
- GitHub : PR Jalon 1 vers `main` créée (#1). Le travail API/sécurité est poussé séparément sur `jalon-2` ; la branche `jalon-1` n'est pas modifiée par ce travail.
