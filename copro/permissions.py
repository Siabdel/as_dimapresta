from rest_framework.permissions import BasePermission

class IsGestionnaireOrSyndic(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.groups.filter(name__in=['Gestionnaire', 'Syndic']).exists()
        )

class IsCS(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.groups.filter(name='CS').exists()
        )