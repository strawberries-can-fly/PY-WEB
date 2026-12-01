from rest_framework import serializers

from config.serializer_mixins import ModelCleanMixin
from .models import Offre


class OffreSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = Offre
        fields = "__all__"
        read_only_fields = [
            "statut",
            "date_proposition",
            "created_at",
            "updated_at",
            "transporteur",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        if request and hasattr(request.user, "entreprise") and self.instance is None:
            attrs["transporteur"] = request.user.entreprise
        return super().validate(attrs)
