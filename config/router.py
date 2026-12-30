from rest_framework import routers

from apps.banco.views import CuentasViewSet, TransferenciaViewSet

router = routers.DefaultRouter()

router.register(r"cuentas", CuentasViewSet, basename="cuentas")
router.register(r"transferencias", TransferenciaViewSet, basename="transferencias")

endpoints = router.urls