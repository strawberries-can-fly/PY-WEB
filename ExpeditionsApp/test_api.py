from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from EntreprisesApp.models import Entreprise, Utilisateur
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule


class ApiSecurityAndCrudTests(APITestCase):
    def setUp(self):
        self.shipper_user = Utilisateur.objects.create_user(
            username="chargeur_api",
            email="chargeur_api@gmail.com",
            password="test-password",
            role="chargeur",
        )
        self.shipper = Entreprise.objects.create(
            raison_sociale="Chargeur API",
            matricule_fiscal="4444444AAM001",
            type_entreprise=Entreprise.Type.CHARGEUR,
            adresse="12 Avenue Habib Bourguiba, Tunis",
            utilisateur=self.shipper_user,
        )
        self.carrier_user = Utilisateur.objects.create_user(
            username="transporteur_api",
            email="transporteur_api@gmail.com",
            password="test-password",
            role="transporteur",
        )
        self.carrier = Entreprise.objects.create(
            raison_sociale="Transporteur API",
            matricule_fiscal="5555555AAM002",
            type_entreprise=Entreprise.Type.TRANSPORTEUR,
            adresse="45 Avenue de France, Sfax",
            utilisateur=self.carrier_user,
        )
        self.vehicle = Vehicule.objects.create(
            immatriculation="API-TUN-100",
            type_vehicule=Vehicule.TypeVehicule.CAMION_PORTEUR,
            capacite_kg=10000,
            entreprise=self.carrier,
        )
        self.expedition = Expedition.objects.create(
            ville_depart="Sfax",
            ville_arrivee="Tunis",
            poids_kg=Decimal("2000"),
            date_souhaitee=timezone.now().date() + timedelta(days=10),
            entreprise=self.shipper,
        )

    def test_anonymous_get_requires_authentication(self):
        response = self.client.get("/api/expeditions/")
        self.assertEqual(response.status_code, 401)

    def test_authenticated_users_can_read_any_expedition_and_vehicle(self):
        self.client.force_authenticate(self.carrier_user)
        self.assertEqual(
            self.client.get(f"/api/expeditions/{self.expedition.pk}/").status_code,
            200,
        )
        self.assertEqual(
            self.client.get(f"/api/vehicules/{self.vehicle.pk}/").status_code,
            200,
        )

    def test_expedition_filter_search_and_pagination(self):
        for index in range(5):
            Expedition.objects.create(
                ville_depart=f"Ville {index}",
                ville_arrivee="Tunis",
                poids_kg=Decimal("1000"),
                date_souhaitee=timezone.now().date() + timedelta(days=10),
                entreprise=self.shipper,
            )
        self.client.force_authenticate(self.shipper_user)

        page = self.client.get("/api/expeditions/?page=2")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data["count"], 6)
        self.assertEqual(len(page.data["results"]), 1)

        exact_filter = self.client.get("/api/expeditions/?ville_depart=sfax")
        self.assertEqual(exact_filter.data["count"], 0)
        search = self.client.get("/api/expeditions/?search=sfax")
        self.assertEqual(search.data["count"], 1)

    def test_readonly_company_post_is_not_allowed(self):
        self.client.force_authenticate(self.shipper_user)
        response = self.client.post(
            "/api/entreprises/",
            {"raison_sociale": "Interdit"},
            format="json",
        )
        self.assertEqual(response.status_code, 405)

    def test_company_list_filter_returns_only_requested_type(self):
        self.client.force_authenticate(self.shipper_user)
        response = self.client.get(
            "/api/entreprises/?type_entreprise=transporteur"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["type_entreprise"],
            Entreprise.Type.TRANSPORTEUR,
        )

    def test_carrier_cannot_create_expedition(self):
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/expeditions/",
            {
                "ville_depart": "Sousse",
                "ville_arrivee": "Tunis",
                "poids_kg": "500",
                "date_souhaitee": str(timezone.now().date() + timedelta(days=10)),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_role_without_company_cannot_create(self):
        user = Utilisateur.objects.create_user(
            username="unlinked_carrier",
            email="unlinked_carrier@gmail.com",
            password="test-password",
            role="transporteur",
        )
        self.client.force_authenticate(user)
        response = self.client.post(
            "/api/vehicules/",
            {
                "immatriculation": "API-TUN-UNLINKED",
                "type_vehicule": "fourgon",
                "capacite_kg": 1000,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_jwt_authentication_and_refresh_endpoints(self):
        token_response = self.client.post(
            "/api/auth/jwt/",
            {"username": self.shipper_user.username, "password": "test-password"},
            format="json",
        )
        self.assertEqual(token_response.status_code, 200)
        self.assertIn("access", token_response.data)
        self.assertIn("refresh", token_response.data)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
        )
        self.assertEqual(self.client.get("/api/expeditions/").status_code, 200)

        refresh_response = self.client.post(
            "/api/auth/jwt/refresh/",
            {"refresh": token_response.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, 200)
        self.assertIn("access", refresh_response.data)

    def test_shipper_create_uses_owned_company(self):
        self.client.force_authenticate(self.shipper_user)
        response = self.client.post(
            "/api/expeditions/",
            {
                "ville_depart": "Sousse",
                "ville_arrivee": "Tunis",
                "poids_kg": "500",
                "date_souhaitee": str(timezone.now().date() + timedelta(days=10)),
                "entreprise": self.carrier.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        expedition = Expedition.objects.get(pk=response.data["id"])
        self.assertEqual(expedition.entreprise, self.shipper)

    def test_expedition_mutation_is_limited_to_owner_or_admin(self):
        self.client.force_authenticate(self.carrier_user)
        denied = self.client.patch(
            f"/api/expeditions/{self.expedition.pk}/",
            {"description": "not permitted"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.shipper_user)
        updated = self.client.patch(
            f"/api/expeditions/{self.expedition.pk}/",
            {"description": "updated by owner"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)

    def test_expedition_api_rejects_same_city_and_past_date(self):
        self.client.force_authenticate(self.shipper_user)
        payload = {
            "ville_depart": "Sfax",
            "ville_arrivee": " sfax ",
            "poids_kg": "500",
            "date_souhaitee": str(timezone.now().date() + timedelta(days=10)),
        }
        same_city = self.client.post(
            "/api/expeditions/", payload, format="json"
        )
        self.assertEqual(same_city.status_code, 400)

        payload["ville_arrivee"] = "Tunis"
        payload["date_souhaitee"] = str(timezone.now().date() - timedelta(days=1))
        past_date = self.client.post(
            "/api/expeditions/", payload, format="json"
        )
        self.assertEqual(past_date.status_code, 400)

    def test_vehicle_capacity_zero_returns_400(self):
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/vehicules/",
            {
                "immatriculation": "API-TUN-101",
                "type_vehicule": "fourgon",
                "capacite_kg": 0,
                "disponible": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_vehicle_model_clean_error_returns_400(self):
        Entreprise.objects.filter(pk=self.carrier.pk).update(
            type_entreprise=Entreprise.Type.CHARGEUR
        )
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/vehicules/",
            {
                "immatriculation": "API-TUN-102",
                "type_vehicule": "fourgon",
                "capacite_kg": 1000,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_valid_offer_and_nested_action(self):
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/offres/",
            {
                "prix": "500.125",
                "delai_jours": 2,
                "expedition": self.expedition.pk,
                "vehicule": self.vehicle.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["prix"], "500.125")
        self.assertEqual(response.data["statut"], Offre.Statut.PROPOSEE)

        self.client.force_authenticate(self.shipper_user)
        response = self.client.get(
            f"/api/expeditions/{self.expedition.pk}/offres/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            self.client.get(f"/api/offres/{response.data[0]['id']}/").status_code,
            200,
        )

    def test_shipper_cannot_create_an_offer(self):
        self.client.force_authenticate(self.shipper_user)
        response = self.client.post(
            "/api/offres/",
            {
                "prix": "500.000",
                "delai_jours": 2,
                "expedition": self.expedition.pk,
                "vehicule": self.vehicle.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_shipper_only_reads_offers_for_own_expeditions(self):
        offer = Offre.objects.create(
            prix=Decimal("500.00"),
            delai_jours=2,
            expedition=self.expedition,
            transporteur=self.carrier,
            vehicule=self.vehicle,
        )
        self.client.force_authenticate(self.shipper_user)
        response = self.client.get(f"/api/offres/{offer.pk}/")
        self.assertEqual(response.status_code, 200)

    def test_duplicate_offer_returns_400(self):
        self.client.force_authenticate(self.carrier_user)
        payload = {
            "prix": "500.00",
            "delai_jours": 2,
            "expedition": self.expedition.pk,
            "vehicule": self.vehicle.pk,
        }
        first = self.client.post("/api/offres/", payload, format="json")
        second = self.client.post("/api/offres/", payload, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 400)

    def test_offer_field_validators_return_400(self):
        self.client.force_authenticate(self.carrier_user)
        for field, value in (("prix", "0"), ("delai_jours", 0)):
            payload = {
                "prix": "500.00",
                "delai_jours": 2,
                "expedition": self.expedition.pk,
                "vehicule": self.vehicle.pk,
                field: value,
            }
            response = self.client.post("/api/offres/", payload, format="json")
            self.assertEqual(response.status_code, 400, response.data)

    def test_offer_clean_errors_return_400(self):
        self.client.force_authenticate(self.carrier_user)
        payload = {
            "prix": "500.00",
            "delai_jours": 2,
            "expedition": self.expedition.pk,
            "vehicule": self.vehicle.pk,
        }

        Expedition.objects.filter(pk=self.expedition.pk).update(
            statut=Expedition.Statut.EN_COURS
        )
        response = self.client.post("/api/offres/", payload, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        Expedition.objects.filter(pk=self.expedition.pk).update(
            statut=Expedition.Statut.PUBLIEE
        )

        Vehicule.objects.filter(pk=self.vehicle.pk).update(disponible=False)
        response = self.client.post("/api/offres/", payload, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        Vehicule.objects.filter(pk=self.vehicle.pk).update(disponible=True)

        small_vehicle = Vehicule.objects.create(
            immatriculation="API-TUN-SMALL",
            type_vehicule=Vehicule.TypeVehicule.CAMIONNETTE,
            capacite_kg=1500,
            entreprise=self.carrier,
        )
        response = self.client.post(
            "/api/offres/",
            {**payload, "vehicule": small_vehicle.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_offer_vehicle_must_belong_to_requesting_carrier(self):
        other_user = Utilisateur.objects.create_user(
            username="other_carrier",
            email="other_carrier@gmail.com",
            password="test-password",
            role="transporteur",
        )
        other_carrier = Entreprise.objects.create(
            raison_sociale="Other carrier",
            matricule_fiscal="6666666AAM003",
            type_entreprise=Entreprise.Type.TRANSPORTEUR,
            adresse="1 Rue de Carthage, Monastir",
            utilisateur=other_user,
        )
        other_vehicle = Vehicule.objects.create(
            immatriculation="API-TUN-OTHER",
            type_vehicule=Vehicule.TypeVehicule.CAMION_PORTEUR,
            capacite_kg=10000,
            entreprise=other_carrier,
        )
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/offres/",
            {
                "prix": "500.000",
                "delai_jours": 2,
                "expedition": self.expedition.pk,
                "vehicule": other_vehicle.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_nested_offers_are_sorted_by_price(self):
        other_user = Utilisateur.objects.create_user(
            username="sorting_carrier",
            email="sorting_carrier@gmail.com",
            password="test-password",
            role="transporteur",
        )
        other_carrier = Entreprise.objects.create(
            raison_sociale="Sorting carrier",
            matricule_fiscal="7777777AAM004",
            type_entreprise=Entreprise.Type.TRANSPORTEUR,
            adresse="2 Rue de Carthage, Monastir",
            utilisateur=other_user,
        )
        other_vehicle = Vehicule.objects.create(
            immatriculation="API-TUN-SORT",
            type_vehicule=Vehicule.TypeVehicule.CAMION_PORTEUR,
            capacite_kg=10000,
            entreprise=other_carrier,
        )
        Offre.objects.create(
            prix=Decimal("800.000"),
            delai_jours=3,
            expedition=self.expedition,
            transporteur=self.carrier,
            vehicule=self.vehicle,
        )
        Offre.objects.create(
            prix=Decimal("600.000"),
            delai_jours=4,
            expedition=self.expedition,
            transporteur=other_carrier,
            vehicule=other_vehicle,
        )
        self.client.force_authenticate(self.shipper_user)
        response = self.client.get(
            f"/api/expeditions/{self.expedition.pk}/offres/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [Decimal(item["prix"]) for item in response.data],
            [Decimal("600.000"), Decimal("800.000")],
        )
