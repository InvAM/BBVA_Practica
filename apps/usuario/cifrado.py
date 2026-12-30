import hmac

from django.conf import settings
from cryptography.fernet import Fernet, MultiFernet

def cifrar(texto: str):
    texto_bytes = texto.encode("utf-8")
    token_cifrado = Fernet(key=settings.FERNET_KEYS[0]).encrypt(texto_bytes)
    return token_cifrado.decode("ascii")

def descifrar(token):
    keys = settings.FERNET_KEYS
    key_list= []
    for key in keys:
        key_list.append(Fernet(key=key))
    f = MultiFernet(key_list)
    token_descifrado = f.decrypt(token)
    return token_descifrado.decode("utf-8")

def indice_ciego(texto: str):
    hmac_bytes = str(settings.DNI_HMAC_KEY).encode("utf-8")
    texto_bytes = texto.encode("utf-8")

    indice = hmac.new(hmac_bytes, msg=texto_bytes, digestmod="sha256")

    return indice.hexdigest()

def recifrar(token):
    keys = settings.FERNET_KEYS
    key_list= []
    for key in keys:
        key_list.append(Fernet(key=key))
    f = MultiFernet(key_list)

    rotated = f.rotate(token)
    return rotated.decode("ascii")
