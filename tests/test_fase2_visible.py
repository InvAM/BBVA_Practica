"""Tests visibles de la fase 2: JWT y cuentas. No los modifiques."""
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.banco.models import Cuenta

pytestmark = pytest.mark.django_db
CLAVE = "clave-segura-123"


@pytest.fixture
def datos():
    U = get_user_model()
    ana = U.objects.create_user(username="ana", password=CLAVE)
    beto = U.objects.create_user(username="beto", password=CLAVE)
    Cuenta.objects.create(numero="001", titular=ana, tipo="AHORRO", saldo=Decimal("100"))
    Cuenta.objects.create(numero="002", titular=ana, tipo="CORRIENTE", sobregiro=Decimal("50"))
    Cuenta.objects.create(numero="900", titular=beto, tipo="AHORRO")
    return ana, beto


def _cliente(username):
    c = APIClient()
    r = c.post("/api/auth/token/", {"username": username, "password": CLAVE}, format="json")
    assert r.status_code == 200, r.content
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return c


def test_fase2_login_devuelve_tokens(datos):
    r = APIClient().post("/api/auth/token/", {"username": "ana", "password": CLAVE}, format="json")
    assert r.status_code == 200
    assert {"access", "refresh"} <= set(r.data)


def test_fase2_sin_token_401(datos):
    assert APIClient().get("/api/cuentas/").status_code == 401


def test_fase2_lista_solo_mis_cuentas(datos):
    r = _cliente("ana").get("/api/cuentas/")
    assert r.status_code == 200
    assert r.data["count"] == 2
    assert [c["numero"] for c in r.data["results"]] == ["001", "002"]
    assert set(r.data["results"][0]) == {"numero", "tipo", "saldo", "sobregiro", "creada"}
    assert r.data["results"][0]["saldo"] == "100.00"


def test_fase2_cuenta_ajena_404(datos):
    c = _cliente("ana")
    assert c.get("/api/cuentas/001/").status_code == 200
    assert c.get("/api/cuentas/900/").status_code == 404


def test_fase2_no_se_crean_cuentas_por_api(datos):
    r = _cliente("ana").post("/api/cuentas/", {"numero": "777", "tipo": "AHORRO"}, format="json")
    assert r.status_code == 405
