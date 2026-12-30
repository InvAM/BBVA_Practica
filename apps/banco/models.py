from django.db import models
from django.conf import settings
from django.db.models import Q, F
from django.db.models.constraints import CheckConstraint
from decimal import Decimal
from apps.banco.choices import AccountType

class Cuenta(models.Model):

    numero = models.CharField(max_length=20, unique=True)
    titular = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="cuentas", on_delete=models.PROTECT)
    tipo = models.CharField(max_length=20, choices=AccountType.choices)
    saldo = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    sobregiro = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:

        constraints = [
            CheckConstraint(condition=Q(sobregiro__gte=0), name="cuenta_sobregiro_greater_than_or_equal_0"),
            CheckConstraint(condition=Q(saldo__gte=-F('sobregiro')), name="cuenta_saldo_greater_than_or_equal_negative_sobregiro"),
            CheckConstraint(condition=Q(tipo=AccountType.CORRIENTE) | Q(sobregiro=Decimal("0")), name="cuenta_corriente_solo_sobregiro")
        ]

    @property
    def limite_inferior(self):
        if self.tipo == AccountType.AHORRO:
            return Decimal("0")
        elif self.tipo == AccountType.CORRIENTE:
            return -self.sobregiro
        else:
            raise ValueError("El tipo ingresado no es valido")
        
    def __str__(self):
        return f"{self.titular} , {self.numero}"


class Transferencia(models.Model):
    origen = models.ForeignKey(Cuenta, related_name="enviadas", on_delete=models.PROTECT)
    destino = models.ForeignKey(Cuenta, related_name="recibidas", on_delete=models.PROTECT)
    monto = models.DecimalField(max_digits=12, decimal_places=2,)
    comision = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    idempotency_key = models.UUIDField(unique=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
            constraints = [
                CheckConstraint(condition=Q(monto__gt=0), name="transferencia_monto_greater_than_zero"),
                CheckConstraint(condition=Q(comision__gte=0), name="transferencia_comision_greater_than_or_equal_zero"),
                CheckConstraint(condition=~Q(origen=F('destino')),  name="transferencia_origen_no_igual_destino")
            ]
    
    def __str__(self):
        return f"{self.origen.titular} , {self.monto} -> {self.destino.titular}"