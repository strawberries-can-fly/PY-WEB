from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets

from .models import Entreprise
from .serializers import EntrepriseSerializer


class EntrepriseViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Entreprise.objects.all().order_by("raison_sociale")
    serializer_class = EntrepriseSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["type_entreprise"]
    search_fields = ["raison_sociale", "matricule_fiscal"]
