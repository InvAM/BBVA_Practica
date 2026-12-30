from decimal import Decimal

from django.db import IntegrityError, transaction

from apps.banco.models import Cuenta, Transferencia
from apps.banco.helpers import validar_monto, validar_decimal
from apps.banco.exceptions import (
    MismaCuenta,
    MontoInvalido,
    CuentaNoEncontrada,
    SaldoInsuficiente,
    ConflictoIdempotencia,
)


def validar_idempotencia(
    *,
    usuario,
    numero_origen,
    numero_destino,
    monto,
    idempotency_key,
):
    transferencia_previa = (
        Transferencia.objects.filter(idempotency_key=idempotency_key)
        .select_related("origen", "destino")
        .first()
    )
    if transferencia_previa is None:
        return None
    elif (
        transferencia_previa.origen.numero != numero_origen
        or transferencia_previa.destino.numero != numero_destino
        or transferencia_previa.monto != monto
        or transferencia_previa.origen.titular_id != usuario.id
    ):
        raise ConflictoIdempotencia("La Idempotency-Key ya se usó con otros datos.")
    else:
        return transferencia_previa


def transferir(
    *,
    usuario,
    numero_origen,
    numero_destino,
    monto,
    idempotency_key,
    comision=Decimal("0"),
) -> Transferencia:

    validar_monto(monto)
    validar_decimal(comision)

    if not comision >= 0:
        raise MontoInvalido("La comision no puede ser menor a 0")

    if numero_origen == numero_destino:
        raise MismaCuenta("No puedes transferirte a la misma cuenta")

    numeros_en_orden = sorted([numero_origen, numero_destino])

    previa = validar_idempotencia(
        usuario=usuario,
        numero_origen=numero_origen,
        numero_destino=numero_destino,
        monto=monto,
        idempotency_key=idempotency_key,
    )

    if previa is not None:
        return previa

    try:

        with transaction.atomic():
            cuentas = list(
                Cuenta.objects.select_for_update()
                .filter(numero__in=numeros_en_orden)
                .order_by("numero")
            )

            por_numero = {c.numero: c for c in cuentas}

            origen = por_numero.get(numero_origen)

            if origen is None or origen.titular_id != usuario.id:
                raise CuentaNoEncontrada("La cuenta que esta buscando no existe")

            destino = por_numero.get(numero_destino)

            if destino is None:
                raise CuentaNoEncontrada("La cuenta que esta buscando no existe")

            total_descontar = monto + comision

            saldo_final = origen.saldo - total_descontar

            if saldo_final < origen.limite_inferior:
                raise SaldoInsuficiente(
                    "No cuenta con el saldo suficiente para realizar la transferencia"
                )

            origen.saldo = saldo_final

            destino.saldo += monto

            origen.save(update_fields=["saldo"])
            destino.save(update_fields=["saldo"])

            transferencia = Transferencia.objects.create(
                origen=origen,
                destino=destino,
                monto=monto,
                comision=comision,
                idempotency_key=idempotency_key,
            )
            return transferencia
    except IntegrityError:
        previa = validar_idempotencia(
            usuario=usuario,
            numero_origen=numero_origen,
            numero_destino=numero_destino,
            monto=monto,
            idempotency_key=idempotency_key,
        )

        if previa is None:
            raise
        else:
            return previa
