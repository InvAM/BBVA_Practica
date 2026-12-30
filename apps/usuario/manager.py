from django.contrib.auth.models import UserManager

from apps.usuario.cifrado import indice_ciego

class UsuarioManager(UserManager):

    def por_dni(self, dni):
        if isinstance(dni, str) and len(dni) == 8 and dni.isascii() and dni.isdigit():
            dni_indice_ciego = indice_ciego(dni)
            return self.filter(dni_hash=dni_indice_ciego).first()

        raise ValueError("El dni no es valido")