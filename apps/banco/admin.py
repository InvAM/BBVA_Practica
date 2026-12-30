from django.contrib import admin

from apps.banco.models import Cuenta, Transferencia

# Register your models here.
admin.site.register(Cuenta)
admin.site.register(Transferencia)
