import uuid
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.banco.choices import AccountType
from apps.banco.models import Cuenta
from apps.banco.services import transferir

PWD = "clave-segura-123"
URL = "/api/transferencias/"
CAMPOS = {"origen", "destino", "monto", "comision", "idempotency_key", "creada"}


@pytest.fixture
def datos(db, settings):
    settings.COMISION_TRANSFERENCIA = Decimal("0")
    U = get_user_model()
    ana = U.objects.create_user(username="ana", password=PWD)
    beto = U.objects.create_user(username="beto", password=PWD)
    Cuenta.objects.create(numero="001", titular=ana, tipo=AccountType.AHORRO, saldo=Decimal("100"))
    Cuenta.objects.create(numero="900", titular=beto, tipo=AccountType.AHORRO, saldo=Decimal("50"))
    return ana, beto


def _cliente(username):
    c = APIClient()
    r = c.post("/api/auth/token/", {"username": username, "password": PWD}, format="json")
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return c


def _post(c, body, key=None):
    headers = {} if key is False else {"Idempotency-Key": str(key or uuid.uuid4())}
    return c.post(URL, body, format="json", headers=headers)


def _saldo(n):
    return Cuenta.objects.get(numero=n).saldo


def test_fase4_sin_token_401(datos):
    r = APIClient().post(URL, {"origen": "001", "destino": "900", "monto": "1"}, format="json",
                         headers={"Idempotency-Key": str(uuid.uuid4())})
    assert r.status_code == 401


def test_fase4_transferencia_201(datos):
    r = _post(_cliente("ana"), {"origen": "001", "destino": "900", "monto": "30.00"})
    assert r.status_code == 201
    assert set(r.data) == CAMPOS
    assert r.data["origen"] == "001" and r.data["destino"] == "900"
    assert r.data["monto"] == "30.00"
    assert _saldo("001") == Decimal("70")
    assert _saldo("900") == Decimal("80")


def test_fase4_sin_idempotency_key_400(datos):
    r = _post(_cliente("ana"), {"origen": "001", "destino": "900", "monto": "30"}, key=False)
    assert r.status_code == 400
    assert r.data["code"] == "idempotency_key_invalida"
    assert _saldo("001") == Decimal("100")


def test_fase4_saldo_insuficiente_422(datos):
    r = _post(_cliente("ana"), {"origen": "001", "destino": "900", "monto": "100.01"})
    assert r.status_code == 422
    assert r.data["code"] == "saldo_insuficiente"
    assert set(r.data) == {"code", "detail"}


def test_fase4_origen_ajeno_404(datos):
    r = _post(_cliente("beto"), {"origen": "001", "destino": "900", "monto": "1"})
    assert r.status_code == 404
    assert r.data["code"] == "cuenta_no_encontrada"


def test_fase4_reintento_mismo_cuerpo_un_cobro(datos):
    c = _cliente("ana")
    key = uuid.uuid4()
    body = {"origen": "001", "destino": "900", "monto": "30"}
    r1 = _post(c, body, key)
    r2 = _post(c, body, key)
    assert r1.status_code == r2.status_code == 201
    assert r1.data == r2.data
    assert _saldo("001") == Decimal("70")


def test_fase4_historial_enviadas_y_recibidas(datos):
    ana, beto = datos
    transferir(usuario=ana, numero_origen="001", numero_destino="900",
               monto=Decimal("10"), idempotency_key=uuid.uuid4())
    transferir(usuario=beto, numero_origen="900", numero_destino="001",
               monto=Decimal("5"), idempotency_key=uuid.uuid4())
    r = _cliente("ana").get(URL)
    assert r.status_code == 200
    assert "count" not in r.data
    montos = [x["monto"] for x in r.data["results"]]
    assert montos == ["5.00", "10.00"]  # la más nueva primero
