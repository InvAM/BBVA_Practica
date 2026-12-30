import pytest
from drf_spectacular.generators import SchemaGenerator
from rest_framework.test import APIClient

URL = "/api/transferencias/"


@pytest.fixture(scope="module")
def schema():
    return SchemaGenerator().get_schema(request=None, public=True)


def _resolver(schema, nodo):
    while "$ref" in nodo:
        nombre = nodo["$ref"].split("/")[-1]
        nodo = schema["components"]["schemas"][nombre]
    return nodo


def _cuerpo(schema, operacion_o_respuesta):
    contenido = operacion_o_respuesta["content"]["application/json"]["schema"]
    return _resolver(schema, contenido)


@pytest.mark.django_db
def test_fase5_schema_y_docs_publicos():
    c = APIClient()
    assert c.get("/api/schema/").status_code == 200
    assert c.get("/api/docs/").status_code == 200


def test_fase5_post_documenta_idempotency_key(schema):
    post = schema["paths"][URL]["post"]
    headers = {p["name"].lower(): p for p in post.get("parameters", []) if p["in"] == "header"}
    assert "idempotency-key" in headers
    assert headers["idempotency-key"]["required"] is True


def test_fase5_post_body_es_el_de_entrada(schema):
    post = schema["paths"][URL]["post"]
    cuerpo = _cuerpo(schema, post["requestBody"])
    assert set(cuerpo["properties"]) == {"origen", "destino", "monto"}


def test_fase5_post_201_es_el_de_salida(schema):
    respuestas = schema["paths"][URL]["post"]["responses"]
    cuerpo = _cuerpo(schema, respuestas["201"])
    assert set(cuerpo["properties"]) == {"origen", "destino", "monto", "comision", "idempotency_key", "creada"}


def test_fase5_post_documenta_errores(schema):
    respuestas = schema["paths"][URL]["post"]["responses"]
    for codigo in ("400", "404", "409", "422"):
        assert codigo in respuestas, f"falta la respuesta {codigo}"
    error = _cuerpo(schema, respuestas["422"])
    assert {"code", "detail"} <= set(error["properties"])


def test_fase5_jwt_en_security_schemes(schema):
    esquemas = schema["components"]["securitySchemes"].values()
    assert any(e.get("type") == "http" and e.get("scheme") == "bearer" for e in esquemas)
