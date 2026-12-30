import uuid
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.banco.choices import AccountType
from apps.banco.exceptions import CuentaNoEncontrada, SaldoInsuficiente
from apps.banco.models import Cuenta, Transferencia
from apps.banco.services import transferir


@pytest.fixture
def datos(db):
    U = get_user_model()
    ana = U.objects.create_user(username="ana", password="clave-segura-123")
    beto = U.objects.create_user(username="beto", password="clave-segura-123")
    Cuenta.objects.create(numero="001", titular=ana, tipo=AccountType.AHORRO, saldo=Decimal("100"))
    Cuenta.objects.create(numero="002", titular=ana, tipo=AccountType.CORRIENTE, sobregiro=Decimal("50"))
    Cuenta.objects.create(numero="900", titular=beto, tipo=AccountType.AHORRO)
    return ana, beto


def _saldo(numero):
    return Cuenta.objects.get(numero=numero).saldo


def test_fase3_transferencia_basica(datos):
    ana, _ = datos
    t = transferir(usuario=ana, numero_origen="001", numero_destino="900",
                   monto=Decimal("30"), idempotency_key=uuid.uuid4())
    assert isinstance(t, Transferencia)
    assert _saldo("001") == Decimal("70")
    assert _saldo("900") == Decimal("30")


def test_fase3_comision_solo_al_origen(datos):
    ana, _ = datos
    transferir(usuario=ana, numero_origen="001", numero_destino="900",
               monto=Decimal("10"), comision=Decimal("2.50"), idempotency_key=uuid.uuid4())
    assert _saldo("001") == Decimal("87.50")
    assert _saldo("900") == Decimal("10")


def test_fase3_ahorro_sin_saldo_no_cambia_nada(datos):
    ana, _ = datos
    with pytest.raises(SaldoInsuficiente):
        transferir(usuario=ana, numero_origen="001", numero_destino="900",
                   monto=Decimal("100.01"), idempotency_key=uuid.uuid4())
    assert _saldo("001") == Decimal("100")
    assert _saldo("900") == Decimal("0")
    assert Transferencia.objects.count() == 0


def test_fase3_corriente_hasta_el_sobregiro(datos):
    ana, _ = datos
    transferir(usuario=ana, numero_origen="002", numero_destino="900",
               monto=Decimal("50"), idempotency_key=uuid.uuid4())
    assert _saldo("002") == Decimal("-50")


def test_fase3_origen_ajeno(datos):
    _, beto = datos
    with pytest.raises(CuentaNoEncontrada):
        transferir(usuario=beto, numero_origen="001", numero_destino="900",
                   monto=Decimal("1"), idempotency_key=uuid.uuid4())
    assert _saldo("001") == Decimal("100")


def test_fase3_misma_key_no_cobra_dos_veces(datos):
    ana, _ = datos
    key = uuid.uuid4()
    t1 = transferir(usuario=ana, numero_origen="001", numero_destino="900",
                    monto=Decimal("30"), idempotency_key=key)
    t2 = transferir(usuario=ana, numero_origen="001", numero_destino="900",
                    monto=Decimal("30"), idempotency_key=key)
    assert t1.pk == t2.pk
    assert _saldo("001") == Decimal("70")
    assert Transferencia.objects.count() == 1
