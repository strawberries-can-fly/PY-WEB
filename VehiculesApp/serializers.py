from rest_framework import serializers

from config.serializer_mixins import ModelCleanMixin
from .models import Vehicule


class VehiculeSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = Vehicule
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at", "entreprise"]

    def validate(self, attrs):
        request = self.context.get("request")
        if request and hasattr(request.user, "entreprise") and self.instance is None:
            attrs["entreprise"] = request.user.entreprise
        return super().validate(attrs)
