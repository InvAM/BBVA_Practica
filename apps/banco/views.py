from rest_framework.viewsets import ReadOnlyModelViewSet, GenericViewSet
from rest_framework import mixins
from apps.banco.models import Cuenta, Transferencia
from apps.banco.serializer import (
    CuentaSerializer,
    ErrorSerializer,
    TransferenciaCrearSerializer,
    TransferenciaSerializer,
)
from django.conf import settings
from rest_framework.response import Response
from rest_framework.status import HTTP_201_CREATED, HTTP_400_BAD_REQUEST
import uuid
from django.db.models import Q
from apps.banco.services import transferir
from apps.banco.pagination import HistorialPaginacion
from drf_spectacular.utils import OpenApiParameter, extend_schema, OpenApiResponse
from drf_spectacular.types import OpenApiTypes


class CuentasViewSet(ReadOnlyModelViewSet):

    serializer_class = CuentaSerializer
    lookup_field = "numero"

    def get_queryset(self):
        user = self.request.user
        if getattr(self, "swagger_fake_view", False):
            return Cuenta.objects.none()
        return Cuenta.objects.filter(titular=user).order_by("numero")


class TransferenciaViewSet(mixins.ListModelMixin, GenericViewSet):

    pagination_class = HistorialPaginacion
    serializer_class = TransferenciaSerializer

    def get_queryset(self):
        user = self.request.user
        return (
            Transferencia.objects.filter(
                Q(origen__titular=user) | Q(destino__titular=user)
            )
            .select_related("origen", "destino")
            .order_by("-creada")
        )

    @extend_schema(
        summary="Transferir dinero",
        request=TransferenciaCrearSerializer,
        responses={
            201: TransferenciaSerializer,
            400: OpenApiResponse(
                response=ErrorSerializer,
                description="{code: idempotency_key_invalida} si falta o es inválida la Idempotency-Key; el formato de DRF ({campo: [mensajes]}) si el body está mal; {code: monto_invalido} (monto 0 o negativo); {code: misma_cuenta} (transferencia apunta a la misma cuenta de origen)",
            ),
            422: OpenApiResponse(
                response=ErrorSerializer,
                description="{code: saldo_insuficiente}, No se pudo realizar la transferencia porque la cuenta de origen no tiene fondos suficientes",
            ),
            404: OpenApiResponse(
                response=ErrorSerializer,
                description="La cuenta origen no existe o no es tuya, o el destino no existe. code: cuenta_no_encontrada",
            ),
            409: OpenApiResponse(
                response=ErrorSerializer,
                description="La Idempotency-Key ya se usó con otro origen, destino o monto. {code: conflicto_idempotencia}",
            ),
        },
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.HEADER,
                required=True,
                description="UUID que genera el cliente, uno por operación. Un reintento con la misma key devuelve la transferencia original sin volver a cobrar",
            )
        ],
    )
    def create(self, request):
        key = request.headers.get("idempotency-key")

        if key is None:
            return Response(
                data={
                    "code": "idempotency_key_invalida",
                    "detail": "Falta el header Idempotency-Key",
                },
                status=HTTP_400_BAD_REQUEST,
            )

        try:
            idempotency_key = uuid.UUID(key)
        except ValueError:
            return Response(
                data={
                    "code": "idempotency_key_invalida",
                    "detail": "Formato de idempotency_key invalido",
                },
                status=HTTP_400_BAD_REQUEST,
            )

        serializer = TransferenciaCrearSerializer(data=request.data)

        serializer.is_valid(raise_exception=True)
        transferencia_data = serializer.validated_data
        response_transferencia = transferir(
            usuario=request.user,
            numero_origen=transferencia_data["origen"],
            numero_destino=transferencia_data["destino"],
            monto=transferencia_data["monto"],
            idempotency_key=idempotency_key,
            comision=settings.COMISION_TRANSFERENCIA,
        )

        serializer_response = TransferenciaSerializer(response_transferencia)
        return Response(data=serializer_response.data, status=HTTP_201_CREATED)
