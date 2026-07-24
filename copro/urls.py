
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ProjetViewSet, IncidentViewSet, ActionViewSet,
    ReleveViewSet, PieceJointeViewSet, GenericUploadView, MeView
)

router = DefaultRouter()
router.register(r'projets', ProjetViewSet)
router.register(r'incidents', IncidentViewSet)
router.register(r'actions', ActionViewSet)
router.register(r'releves', ReleveViewSet)
router.register(r'pieces-jointes', PieceJointeViewSet)

urlpatterns = [
    path('me/', MeView.as_view(), name='me'),
    path('', include(router.urls)),
    path('upload/', GenericUploadView.as_view(), name='generic_upload'),
]