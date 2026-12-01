from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from config.serializer_mixins import ModelCleanMixin
from .models import Expedition


class ExpeditionSerializer(ModelCleanMixin, serializers.ModelSerializer):
    class Meta:
        model = Expedition
        fields = "__all__"
        read_only_fields = ["reference", "created_at", "updated_at", "entreprise"]

    def validate_date_souhaitee(self, value):
        if value < date.today():
            raise serializers.ValidationError(
                "La date souhaitée ne peut pas être dans le passé."
            )
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        if request and hasattr(request.user, "entreprise") and self.instance is None:
            attrs["entreprise"] = request.user.entreprise
        attrs = super().validate(attrs)
        departure = attrs.get(
            "ville_depart",
            getattr(self.instance, "ville_depart", None),
        )
        arrival = attrs.get(
            "ville_arrivee",
            getattr(self.instance, "ville_arrivee", None),
        )
        if departure and arrival:
            if " ".join(departure.strip().casefold().split()) == " ".join(
                arrival.strip().casefold().split()
            ):
                raise serializers.ValidationError(
                    {"ville_arrivee": "La ville d'arrivée doit être différente du départ."}
                )
        return attrs
