from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from config.permissions import IsOwnerEntrepriseOrAdmin, IsTransporteur
from .models import Offre
from .serializers import OffreSerializer


class OffreViewSet(viewsets.ModelViewSet):
    queryset = Offre.objects.all().order_by("-created_at")
    serializer_class = OffreSerializer
    owner_field = "transporteur"
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["expedition", "statut", "transporteur"]
    search_fields = []
    ordering_fields = ["prix", "delai_jours", "date_proposition"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = Offre.objects.select_related(
            "expedition", "transporteur", "vehicule"
        ).order_by("-created_at")
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if getattr(user, "role", None) in ("admin", "administrateur") or user.is_superuser:
            return queryset
        if hasattr(user, "entreprise"):
            company = user.entreprise
            if user.role == "transporteur":
                return queryset.filter(transporteur=company)
            if user.role == "chargeur":
                return queryset.filter(expedition__entreprise=company)
        return queryset.none()

    def perform_create(self, serializer):
        serializer.save(transporteur=self.request.user.entreprise)
