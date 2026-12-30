from rest_framework.views import exception_handler
from rest_framework.response import Response
from apps.banco.exceptions import (
    ConflictoIdempotencia,
    CuentaNoEncontrada,
    ErrorBanco,
    MismaCuenta,
    MontoInvalido,
    SaldoInsuficiente,
)

from rest_framework import status

MAPEO = {
    MontoInvalido: (status.HTTP_400_BAD_REQUEST, "monto_invalido"),
    CuentaNoEncontrada: (status.HTTP_404_NOT_FOUND, "cuenta_no_encontrada"),
    MismaCuenta: (status.HTTP_400_BAD_REQUEST, "misma_cuenta"),
    SaldoInsuficiente: (status.HTTP_422_UNPROCESSABLE_ENTITY, "saldo_insuficiente"),
    ConflictoIdempotencia: (status.HTTP_409_CONFLICT, "conflicto_idempotencia"),
    ErrorBanco: (status.HTTP_500_INTERNAL_SERVER_ERROR, "error_banco")
}


def manejar_errores(exc, context):
    respuesta = exception_handler(exc, context)
    if respuesta is not None:
        return respuesta

    for clase, (status_http, code) in MAPEO.items():
        if isinstance(exc, clase):
            return Response({"code": code, "detail": str(exc)}, status=status_http)
    return None
