from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.permissions import (
    IsChargeur,
    IsOwnerEntrepriseOrAdmin,
)
from OffresApp.serializers import OffreSerializer
from .models import Expedition
from .serializers import ExpeditionSerializer


class ExpeditionViewSet(viewsets.ModelViewSet):
    queryset = Expedition.objects.all().order_by("-created_at")
    serializer_class = ExpeditionSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["statut", "ville_depart", "ville_arrivee", "entreprise"]
    search_fields = ["reference", "description", "ville_depart", "ville_arrivee"]
    ordering_fields = ["date_souhaitee", "poids_kg", "created_at"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsChargeur()]
        if self.action in ("update", "partial_update", "destroy", "retrieve", "offres"):
            if self.action == "offres":
                return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(entreprise=self.request.user.entreprise)

    @action(detail=True, methods=["get"])
    def offres(self, request, pk=None):
        expedition = self.get_object()
        offres = expedition.offres.order_by("prix", "delai_jours")
        return Response(OffreSerializer(offres, many=True).data)
