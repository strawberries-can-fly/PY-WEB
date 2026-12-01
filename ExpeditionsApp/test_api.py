from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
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

    def test_readonly_company_post_is_not_allowed(self):
        self.client.force_authenticate(self.shipper_user)
        response = self.client.post(
            "/api/entreprises/",
            {"raison_sociale": "Interdit"},
            format="json",
        )
        self.assertEqual(response.status_code, 405)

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

    def test_valid_offer_and_nested_action(self):
        self.client.force_authenticate(self.carrier_user)
        response = self.client.post(
            "/api/offres/",
            {
                "prix": "500.00",
                "delai_jours": 2,
                "expedition": self.expedition.pk,
                "vehicule": self.vehicle.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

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
