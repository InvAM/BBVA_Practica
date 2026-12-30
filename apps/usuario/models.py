from django.db import models
from django.contrib.auth.models import AbstractUser

from apps.usuario.cifrado import cifrar, indice_ciego, descifrar
from apps.usuario.manager import UsuarioManager


class Usuario(AbstractUser):
    dni = models.CharField(max_length=8)
    dni_cifrado = models.TextField(null=True, blank=True)
    dni_hash = models.CharField(max_length=64, unique=True, blank=True, null=True)
    objects = UsuarioManager()

    def set_dni(self, dni: str):
        if isinstance(dni, str) and len(dni) == 8 and dni.isascii() and dni.isdigit():
            dni_cifrado = cifrar(dni)
            dni_indice_ciego = indice_ciego(dni)
            self.dni_cifrado = dni_cifrado
            self.dni_hash = dni_indice_ciego
            return
        raise ValueError("El dni no es valido")

    def get_dni(self):
        if not self.dni_cifrado:
            return None
        return descifrar(self.dni_cifrado)
        
    class Meta:
        verbose_name = "Usuario"
