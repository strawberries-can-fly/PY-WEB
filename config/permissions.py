from rest_framework import permissions


class IsChargeur(permissions.BasePermission):
    message = "Reserved for shippers."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "chargeur"
            and hasattr(request.user, "entreprise")
        )


class IsTransporteur(permissions.BasePermission):
    message = "Reserved for carriers."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "transporteur"
            and hasattr(request.user, "entreprise")
        )


class IsOwnerEntrepriseOrAdmin(permissions.BasePermission):
    message = "You do not own this resource."

    def has_object_permission(self, request, view, obj):
        if getattr(request.user, "role", None) in ("admin", "administrateur"):
            return True
        if getattr(request.user, "is_superuser", False):
            return True

        owner_field = getattr(view, "owner_field", "entreprise")
        owner = getattr(obj, owner_field, None)
        if not hasattr(request.user, "entreprise"):
            return False
        company = request.user.entreprise
        if owner and owner.pk == company.pk:
            return True
        return bool(
            request.method in permissions.SAFE_METHODS
            and getattr(obj, "expedition", None)
            and obj.expedition.entreprise_id == company.pk
        )
