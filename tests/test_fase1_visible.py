"""Tests visibles de la fase 1: modelos. No los modifiques."""
import uuid
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.banco.models import Cuenta, Transferencia

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana():
    return get_user_model().objects.create_user(username="ana", password="clave-segura-123")


def test_fase1_cuenta_valores_por_defecto(ana):
    c = Cuenta.objects.create(numero="001", titular=ana, tipo="AHORRO")
    c.refresh_from_db()
    assert c.saldo == Decimal("0")
    assert c.sobregiro == Decimal("0")
    assert c.creada is not None
    assert list(ana.cuentas.all()) == [c]


def test_fase1_numero_unico(ana):
    Cuenta.objects.create(numero="001", titular=ana, tipo="AHORRO")
    with transaction.atomic(), pytest.raises(IntegrityError):
        Cuenta.objects.create(numero="001", titular=ana, tipo="CORRIENTE")


def test_fase1_sobregiro_negativo_rechazado_por_la_bd(ana):
    with transaction.atomic(), pytest.raises(IntegrityError):
        Cuenta.objects.create(numero="009", titular=ana, tipo="CORRIENTE", sobregiro=Decimal("-1"))


def test_fase1_transferencia_y_related_names(ana):
    a = Cuenta.objects.create(numero="001", titular=ana, tipo="AHORRO")
    b = Cuenta.objects.create(numero="002", titular=ana, tipo="AHORRO")
    t = Transferencia.objects.create(
        origen=a, destino=b, monto=Decimal("10.00"), comision=Decimal("0.50"),
        idempotency_key=uuid.uuid4(),
    )
    assert list(a.enviadas.all()) == [t]
    assert list(b.recibidas.all()) == [t]
