from decimal import Decimal, ROUND_HALF_UP

from apps.banco.exceptions import MontoInvalido


def validar_decimal(monto):
    if not isinstance(monto, Decimal):
        raise TypeError("El monto debe ser tipo decimal")
    if monto.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != monto:
        raise MontoInvalido("El monto es maximo 2 decimales")


def validar_monto(monto):
    validar_decimal(monto)

    if not monto > 0:
        raise MontoInvalido("El monto no puede ser menor a 0")


