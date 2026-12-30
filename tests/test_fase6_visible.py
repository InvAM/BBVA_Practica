import hashlib

import pytest
from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.db import IntegrityError

DNI = "12345678"


@pytest.fixture(autouse=True)
def claves(settings):
    settings.FERNET_KEYS = [Fernet.generate_key().decode()]
    settings.DNI_HMAC_KEY = "clave-hmac-de-prueba-no-usar-en-produccion"


def test_fase6_cifrar_y_descifrar():
    from apps.usuario.cifrado import cifrar, descifrar
    token = cifrar(DNI)
    assert DNI not in token
    assert descifrar(token) == DNI


def test_fase6_mismo_dni_dos_tokens_distintos():
    from apps.usuario.cifrado import cifrar
    assert cifrar(DNI) != cifrar(DNI)


def test_fase6_indice_ciego():
    from apps.usuario.cifrado import indice_ciego
    h = indice_ciego(DNI)
    assert h == indice_ciego(DNI)
    assert len(h) == 64 and int(h, 16) >= 0
    assert h != hashlib.sha256(DNI.encode()).hexdigest()  # con clave, no SHA-256 pelado


@pytest.mark.django_db
def test_fase6_la_bd_no_guarda_el_dni_legible():
    U = get_user_model()
    u = U.objects.create_user(username="ana", password="clave-segura-123")
    u.set_dni(DNI)
    u.save()
    fila = U.objects.filter(pk=u.pk).values("dni_cifrado", "dni_hash").get()
    assert DNI not in fila["dni_cifrado"]
    assert DNI not in fila["dni_hash"]
    assert U.objects.get(pk=u.pk).get_dni() == DNI


@pytest.mark.django_db
def test_fase6_buscar_por_dni():
    U = get_user_model()
    u = U.objects.create_user(username="ana", password="clave-segura-123")
    u.set_dni(DNI)
    u.save()
    assert U.objects.por_dni(DNI) == u
    assert U.objects.por_dni("87654321") is None


@pytest.mark.django_db
def test_fase6_dni_unico():
    U = get_user_model()
    a = U.objects.create_user(username="ana", password="clave-segura-123")
    a.set_dni(DNI)
    a.save()
    b = U.objects.create_user(username="beto", password="clave-segura-123")
    b.set_dni(DNI)
    with pytest.raises(IntegrityError):
        b.save()


@pytest.mark.parametrize("malo", ["1234", "123456789", "1234567a", ""])
def test_fase6_dni_invalido(malo):
    U = get_user_model()
    with pytest.raises(ValueError):
        U(username="x").set_dni(malo)
