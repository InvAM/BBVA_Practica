from rest_framework import serializers

from apps.banco.models import Cuenta, Transferencia
from apps.banco.exceptions import MismaCuenta


class CuentaSerializer(serializers.ModelSerializer):

    class Meta:
        model = Cuenta
        fields = ["numero", "tipo", "saldo", "sobregiro", "creada"]
        read_only_fields = fields


class TransferenciaCrearSerializer(serializers.Serializer):
    origen = serializers.CharField(max_length=20)
    destino = serializers.CharField(max_length=20)
    monto = serializers.DecimalField(max_digits=12, decimal_places=2)


class TransferenciaSerializer(serializers.ModelSerializer):
    origen = serializers.SlugRelatedField(slug_field="numero", read_only=True)
    destino = serializers.SlugRelatedField(slug_field="numero", read_only=True)

    class Meta:
        model = Transferencia
        fields = ["origen", "destino", "monto", "comision", "idempotency_key", "creada"]
        read_only_fields = fields


class ErrorSerializer(serializers.Serializer):
    code = serializers.CharField(
        help_text="identificador estable del error; el cliente lo compara"
    )
    detail = serializers.CharField(
        help_text="descripción para el desarrollador; puede cambiar"
    )
