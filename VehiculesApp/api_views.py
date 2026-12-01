from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from config.permissions import IsOwnerEntrepriseOrAdmin, IsTransporteur
from .models import Vehicule
from .serializers import VehiculeSerializer


class VehiculeViewSet(viewsets.ModelViewSet):
    queryset = Vehicule.objects.all().order_by("-created_at")
    serializer_class = VehiculeSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["type_vehicule", "disponible", "entreprise"]
    search_fields = ["immatriculation"]
    ordering_fields = ["capacite_kg", "created_at"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if getattr(user, "role", None) in ("admin", "administrateur") or user.is_superuser:
            return queryset
        if hasattr(user, "entreprise"):
            return queryset.filter(entreprise=user.entreprise)
        return queryset.none()

    def perform_create(self, serializer):
        serializer.save(entreprise=self.request.user.entreprise)
