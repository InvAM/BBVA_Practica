from django.db import models


class AccountType(models.TextChoices):
    AHORRO = "AHORRO","Ahorro"
    CORRIENTE = "CORRIENTE", "Corriente"