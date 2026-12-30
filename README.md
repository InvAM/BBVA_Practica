# Ejercicio 03: API de transferencias con Django REST Framework

Modo guiado, por fases. **Sin IA:** el código lo escribes tú. Claude explica, da pistas, revisa y corre tests ocultos al cerrar cada fase.

## Escenario
Un banco expone a sus clientes una API para ver sus cuentas y transferir dinero. Cada cliente es un `User` de Django y **solo puede ver y mover el dinero de sus propias cuentas**.

## Contrato (fijo, como en una prueba real)
Los nombres de abajo son obligatorios: los tests ocultos los importan tal cual.

- Carpeta del proyecto: esta (`practica/ej03_drf/`), con su propio `.venv`.
- Proyecto Django: `config` (creado con `django-admin startproject config .`).
- App: `apps/banco` (se importa como `apps.banco`).
- Usuario personalizado: `Usuario(AbstractUser)`, con `AUTH_USER_MODEL` configurado **antes del primer `migrate`**. Mantiene `username`, porque los tests crean usuarios con `create_user(username=..., password=...)`.
- Base de datos: PostgreSQL local, base `banco_practica`.

| Método | Ruta | Qué hace | Fase |
|---|---|---|---|
| POST | `/api/auth/token/` | login: devuelve `access` y `refresh` | 2 |
| POST | `/api/auth/token/refresh/` | nuevo `access` a partir del `refresh` | 2 |
| GET | `/api/cuentas/` | lista **solo mis** cuentas, paginada | 2 |
| GET | `/api/cuentas/{numero}/` | detalle; **404** si no existe o no es mía | 2 |
| POST | `/api/transferencias/` | transfiere; exige el header `Idempotency-Key`; devuelve 201 con el comprobante | 3 y 4 |
| GET | `/api/transferencias/` | mi historial (enviadas y recibidas), paginado | 4 |
| GET | `/api/schema/` y `/api/docs/` | OpenAPI y Swagger con el botón **Authorize** | 5 |

## Reglas de negocio (las del ej02)
- Montos con `Decimal`, mayores que 0.
- Cuenta de ahorro: el saldo nunca queda negativo. Cuenta corriente: el saldo puede bajar hasta `-sobregiro`.
- Al origen se le descuenta monto + comisión; al destino le llega solo el monto. La comisión se inyecta en el servicio.
- Si algo falla, **ninguna** cuenta cambia.

## Fases
1. **Proyecto, modelos y migraciones** ✓ (14 dic)
2. **JWT y `GET /api/cuentas/` con permisos** ✓ (15 dic)
3. **Servicio de transferencias: `atomic`, `select_for_update`, orden de bloqueo, idempotencia** ✓ (18 dic)
4. **`POST /api/transferencias/` y el mapeo de errores a códigos HTTP** ✓ (20 dic)
5. **OpenAPI con drf-spectacular y prueba desde Swagger** ✓ (26 dic)
6. **DNI del titular cifrado con Fernet (encriptación a nivel de aplicación)** ← estás aquí (ver sección "Fase 6" abajo)
7. Opcional: `docker-compose`, colección de Postman y GitHub Actions corriendo los tests

---

## Fase 1: proyecto, modelos y migraciones

### 1.1 Entorno (lo haces tú)
1. Crea el `.venv` dentro de esta carpeta y actívalo.
2. Instala: `django`, `djangorestframework`, `djangorestframework-simplejwt`, `drf-spectacular`, `psycopg[binary]`, `python-dotenv`, `cryptography`, `pytest`, `pytest-django`.
3. Crea el proyecto `config` y la app `banco`, y registra `rest_framework` y `banco` en `INSTALLED_APPS`.

### 1.2 Base de datos
1. En pgAdmin crea la base `banco_practica`.
2. El usuario de Postgres que uses necesita permiso **CREATEDB**: pytest-django crea y borra una base `test_banco_practica` en cada corrida.
3. **Nada de credenciales en `settings.py`:** el `SECRET_KEY` y los datos de la BD van en un archivo `.env` que lees con `python-dotenv`. Deja un `.env.example` sin valores reales.

### 1.3 Modelos en `banco/models.py`

**`Cuenta`**

| Campo | Tipo y reglas |
|---|---|
| `numero` | texto, máximo 20, **único** |
| `titular` | FK al usuario (`settings.AUTH_USER_MODEL`), `related_name="cuentas"` |
| `tipo` | choices `AHORRO` / `CORRIENTE` |
| `saldo` | decimal, 12 dígitos y 2 decimales, por defecto 0 |
| `sobregiro` | decimal, 12 dígitos y 2 decimales, por defecto 0 |
| `creada` | fecha y hora, se llena sola al crear |

Restricción **en la BD** (`CheckConstraint`): `sobregiro >= 0`.

**`Transferencia`**

| Campo | Tipo y reglas |
|---|---|
| `origen` | FK a `Cuenta`, `related_name="enviadas"`, **no se puede borrar una cuenta con transferencias** |
| `destino` | FK a `Cuenta`, `related_name="recibidas"`, la misma regla |
| `monto` | decimal, 12 dígitos y 2 decimales |
| `comision` | decimal, 12 dígitos y 2 decimales |
| `idempotency_key` | UUID, **único** |
| `creada` | fecha y hora, se llena sola al crear |

Registra los dos modelos en el admin.

### 1.4 Tests
Crea `pytest.ini` en esta carpeta para que pytest-django sepa qué settings usar. Luego:
```powershell
.venv\Scripts\python -m pytest tests -q
```

### Preguntas para pensar antes de programar (respóndelas en el chat)
1. ¿Por qué `on_delete` de `origen` y `destino` no debe ser `CASCADE`? ¿Qué pasaría con el historial?
2. Ya validas `sobregiro >= 0` en Python. ¿Para qué repetirlo como `CheckConstraint` en la BD?
3. ¿La regla "el saldo no puede quedar por debajo de `-sobregiro`" va en el modelo, en el serializer o en el servicio? ¿Por qué?
4. ¿Por qué `idempotency_key` va en `Transferencia` con `unique=True` y no en una caché?

### Checklist antes de decir "listo"
- [ ] `python manage.py makemigrations` y `migrate` corren sin errores contra Postgres
- [ ] Ves las tablas en pgAdmin
- [ ] `createsuperuser` y entras al admin
- [ ] `.env` fuera del código; `.env.example` existe
- [ ] Los tests visibles de `tests/test_fase1_visible.py` pasan

---

## Fase 2: JWT y `GET /api/cuentas/`

### 2.1 Configuración
- En `REST_FRAMEWORK`: autenticación JWT por defecto, permiso `IsAuthenticated` por defecto y paginación por número de página.
- `SIMPLE_JWT`: el access dura 5 minutos y el refresh 1 día. Activa la rotación de los refresh y el blacklist (necesita su app en `INSTALLED_APPS` y `migrate`).

### 2.2 Contrato de esta fase

| Petición | Respuesta |
|---|---|
| `POST /api/auth/token/` con `{"username", "password"}` correctos | 200 con `access` y `refresh` |
| ídem con contraseña incorrecta | 401 |
| `POST /api/auth/token/refresh/` con `{"refresh"}` | 200 con un `access` nuevo |
| `GET /api/cuentas/` sin token | 401 |
| `GET /api/cuentas/` con token | 200, paginada (`count`, `next`, `previous`, `results`), **solo mis cuentas**, ordenadas por `numero` |
| `GET /api/cuentas/{numero}/` mía | 200 |
| `GET /api/cuentas/{numero}/` ajena o inexistente | 404 (el mismo cuerpo en los dos casos) |
| `POST`, `PUT`, `PATCH` o `DELETE` en `/api/cuentas/...` | 405 |

Cada cuenta se devuelve **exactamente** con estos campos: `numero`, `tipo`, `saldo`, `sobregiro`, `creada`. Los montos van como texto con 2 decimales (`"100.00"`), que es el comportamiento por defecto de DRF con `DecimalField`.

### 2.3 Tests
```powershell
venv\Scripts\python -m pytest tests -q
```

### Checklist antes de decir "listo"
- [ ] Probaste el login y `GET /api/cuentas/` desde Postman o curl con el header `Authorization: Bearer <access>`
- [ ] Con el token de otro usuario, la cuenta ajena da 404
- [ ] Los tests de `tests/test_fase2_visible.py` pasan, y los de la fase 1 siguen pasando

---

## Fase 3: el servicio de transferencias

Aquí no hay views ni URLs. Es **una función de Python** que hace la transferencia de forma segura. En la fase 4, la view solo la llamará.

### 3.1 Contrato

Archivo `apps/banco/exceptions.py`, con esta jerarquía:

| Excepción | Cuándo |
|---|---|
| `ErrorBanco(Exception)` | base de todas las demás |
| `MontoInvalido` | monto ≤ 0, o con más de 2 decimales |
| `CuentaNoEncontrada` | el origen no existe **o no es del usuario**; o el destino no existe |
| `MismaCuenta` | origen y destino son la misma cuenta |
| `SaldoInsuficiente` | el origen no alcanza para monto + comisión |
| `ConflictoIdempotencia` | la key ya se usó con **otros** datos |

Archivo `apps/banco/services.py`:

```python
def transferir(*, usuario, numero_origen, numero_destino, monto, idempotency_key, comision=Decimal("0")) -> Transferencia
```

El `*` obliga a pasar todo por nombre: `transferir(usuario=ana, numero_origen="001", ...)`.

### 3.2 Reglas
1. Valida el monto **antes** de tocar la BD.
2. El origen tiene que ser **del usuario**. El destino puede ser de cualquiera.
3. Todo pasa dentro de **una sola** transacción: o se aplica completo, o nada.
4. Bloquea las **dos** cuentas con `select_for_update`, **siempre en el mismo orden** (por `numero`), sin importar cuál es origen y cuál destino.
5. Al origen se le descuenta `monto + comision`. Al destino le llega `monto`. Ahorro: nunca bajo 0. Corriente: nunca bajo `-sobregiro`.
6. La `Transferencia` se guarda con su `idempotency_key` **en la misma transacción** que mueve el dinero.
7. Si la key ya existe:
   - con el mismo origen, destino y monto → devuelve **esa misma** `Transferencia` y **no** mueve dinero otra vez.
   - con otros datos → `ConflictoIdempotencia`.
8. Si se lanza cualquier excepción, **ningún saldo cambia**.

### 3.3 Preguntas antes de programar (respóndelas en el chat)
1. ¿Por qué esta lógica va en un servicio y no en la view ni en el serializer?
2. ¿Por qué una cuenta ajena lanza `CuentaNoEncontrada` y no algo como `SinPermiso`?
3. Ana transfiere 001→002 y, al mismo tiempo, Beto transfiere 002→001. Si cada uno bloquea primero "su origen", ¿qué pasa? ¿Cómo lo evita la regla 4?
4. Llegan **dos** requests con la misma key en el mismo milisegundo. Los dos buscan la key, ninguno la encuentra y los dos siguen. ¿Qué evita que se cobre dos veces? ¿Qué excepción salta, y qué haces con ella?
5. ¿Por qué `Decimal` y no `float`? ¿Qué devuelve `0.1 + 0.2` en Python?

### 3.4 Tests
```powershell
venv\Scripts\python -m pytest tests -q
```
Los ocultos de esta fase incluyen una prueba de **concurrencia real**: varios hilos retiran de la misma cuenta al mismo tiempo. Sin un bloqueo bien puesto, falla.

### Checklist antes de decir "listo"
- [ ] Respondiste las 5 preguntas
- [ ] Los tests de `tests/test_fase3_visible.py` pasan, y los de las fases 1 y 2 siguen pasando
- [ ] Probaste una transferencia en `manage.py shell` y viste los saldos en pgAdmin

---

## Fase 4: la API de transferencias

La view **no tiene lógica de negocio**: recibe, valida el formato, llama a `transferir` y traduce el resultado a HTTP.

### 4.1 `POST /api/transferencias/`

**Request**
- Header `Authorization: Bearer <access>`.
- Header **`Idempotency-Key`**: un UUID generado por el cliente. Es obligatorio.
- Body:
  ```json
  { "origen": "001", "destino": "900", "monto": "30.00" }
  ```
  La comisión **no** viene en el body: la decide el banco. Se lee de `settings.COMISION_TRANSFERENCIA` (un `Decimal`) y la view se la pasa al servicio.

**Respuesta exitosa: 201**
```json
{ "origen": "001", "destino": "900", "monto": "30.00", "comision": "0.00",
  "idempotency_key": "…", "creada": "…" }
```
- Exactamente esos 6 campos. `origen` y `destino` van como **número de cuenta**, no como id.
- Un reintento con la misma key y los mismos datos devuelve **201 con el mismo cuerpo**, sin cobrar otra vez.

**Errores.** Todos los errores de negocio responden con este cuerpo:
```json
{ "code": "saldo_insuficiente", "detail": "texto para el desarrollador" }
```

| Situación | HTTP | `code` |
|---|---|---|
| Sin token | 401 | (el de DRF) |
| Falta `Idempotency-Key`, o no es un UUID válido | 400 | `idempotency_key_invalida` |
| Body mal formado (falta un campo, el monto no es número, tiene más de 2 decimales) | 400 | (el formato por defecto de DRF) |
| `MontoInvalido` | 400 | `monto_invalido` |
| `MismaCuenta` | 400 | `misma_cuenta` |
| `CuentaNoEncontrada` | 404 | `cuenta_no_encontrada` |
| `SaldoInsuficiente` | 422 | `saldo_insuficiente` |
| `ConflictoIdempotencia` | 409 | `conflicto_idempotencia` |
| Cualquier otra excepción | 500 | (no la atrapes) |

### 4.2 `GET /api/transferencias/`
- El historial del usuario: las transferencias donde **el origen o el destino** es una cuenta suya. Nunca las de otros.
- Ordenado de la más nueva a la más vieja.
- Paginado con **cursor** (`CursorPagination`, solo para esta view). La respuesta tiene `next`, `previous` y `results`, sin `count`.
- Los mismos 6 campos del 201.
- Sin N+1: listar 50 transferencias no puede hacer 100 consultas.

### 4.3 Preguntas antes de programar (respóndelas en el chat)
1. ¿Por qué `SaldoInsuficiente` es 422 y no 400? ¿Y por qué `CuentaNoEncontrada` es 404 y no 400?
2. ¿Dónde traduces las excepciones a HTTP? Hay 3 opciones: un `try/except` en la view, un `EXCEPTION_HANDLER` propio de DRF, o que cada excepción herede de `APIException` con su `status_code`. ¿Cuál eliges y cuál descartas? ¿Por qué?
3. Si el serializer ya rechaza un monto con 3 decimales, ¿para qué sigue el chequeo en el servicio?
4. ¿Por qué la comisión no viene en el body?
5. El historial muestra "enviadas **o** recibidas". ¿Con qué herramienta de Django expresas ese **o** en una sola consulta?

### 4.4 Tests
```powershell
venv\Scripts\python -m pytest tests -q
```

### Checklist antes de decir "listo"
- [ ] Respondiste las 5 preguntas
- [ ] En Postman: una transferencia, un reintento con la misma key y una con saldo insuficiente
- [ ] Los tests de `tests/test_fase4_visible.py` pasan, y los de las fases 1 a 3 siguen pasando

---

## Fase 5: OpenAPI con drf-spectacular

La API se documenta **sola** a partir del código, en formato OpenAPI 3: es el contrato que lee el frontend, QA o cualquier otro equipo. Swagger UI es la página que lo muestra y te deja probarlo.

### 5.1 Configuración
- Registra `drf_spectacular` en `INSTALLED_APPS`.
- En `REST_FRAMEWORK`: `DEFAULT_SCHEMA_CLASS` → la `AutoSchema` de spectacular.
- `SPECTACULAR_SETTINGS`: `TITLE`, `DESCRIPTION`, `VERSION` y `SERVE_INCLUDE_SCHEMA = False` (para que el propio endpoint del schema no aparezca en la documentación).
- URLs:

| Ruta | Qué es |
|---|---|
| `/api/schema/` | el documento OpenAPI (YAML, o JSON con `?format=json`) |
| `/api/docs/` | Swagger UI, apuntando al schema |

### 5.2 Lo que spectacular no puede adivinar
Tu `create` lo escribiste a mano, así que spectacular **no sabe**:
- que el body se valida con `TransferenciaCrearSerializer` (va a creer que es `TransferenciaSerializer`, el de `serializer_class`);
- que existe el header `Idempotency-Key`;
- qué errores devuelve y con qué forma.

Documéntalo con **`@extend_schema`** sobre `create`:

| Qué | Debe quedar |
|---|---|
| Request body | `TransferenciaCrearSerializer`: solo `origen`, `destino` y `monto` |
| Header | `Idempotency-Key`, tipo UUID, **obligatorio** |
| 201 | `TransferenciaSerializer` |
| 400, 404, 409, 422 | un serializer de error con `code` y `detail` (créalo **solo** para documentar: nunca se usa para validar) |

Además:
- Agrega `help_text` a los campos del serializer de entrada. Es la descripción que ve quien lee la documentación.
- Un `summary` corto para cada endpoint de transferencias.

### 5.3 Preguntas antes de programar (respóndelas en el chat)
1. ¿Para qué sirve un schema OpenAPI más allá de "tener documentación"? Nombra al menos 2 usos que no sean leerlo.
2. ¿`/api/docs/` debería ser público en producción, en un banco? ¿Qué harías?
3. ¿Por qué un serializer "solo para documentar" el error, si el handler arma ese dict a mano?
4. Si mañana alguien agrega un campo al serializer de entrada y se olvida de avisar al frontend, ¿cómo lo detectarías **automáticamente**?

### 5.4 Tests
```powershell
venv\Scripts\python -m pytest tests -q
venv\Scripts\python manage.py spectacular --file schema.yml --validate --fail-on-warn
```
El segundo comando genera el schema y **falla si hay advertencias**. Es lo que se pone en un pipeline de CI.

### Checklist antes de decir "listo"
- [ ] Respondiste las 4 preguntas
- [ ] En `/api/docs/`: login, **Authorize** con el access, y una transferencia exitosa desde Swagger
- [ ] `spectacular --validate --fail-on-warn` termina sin errores
- [ ] Los tests de `tests/test_fase5_visible.py` pasan, y los de las fases 1 a 4 siguen pasando

---

## Fase 6: el DNI cifrado con Fernet

Hoy el DNI se guarda **en texto plano**. Si alguien obtiene un volcado de la base de datos (un backup filtrado, un SQL injection, un empleado con acceso de lectura), tiene los DNI de todos los clientes. La meta: que la base de datos guarde **solo datos cifrados**, y que la clave viva **fuera** de ella.

### 6.1 Contrato

**Archivo `apps/usuario/cifrado.py`:**

| Función | Qué hace |
|---|---|
| `cifrar(texto: str) -> str` | cifra con Fernet usando la clave **actual** y devuelve el token como texto |
| `descifrar(token: str) -> str` | descifra con **cualquiera** de las claves configuradas. Si ninguna sirve, deja salir la excepción de Fernet (nunca devuelvas basura) |
| `recifrar(token: str) -> str` | vuelve a cifrar un token viejo con la clave actual (rotación) |
| `indice_ciego(texto: str) -> str` | HMAC-SHA256 del texto con una clave **distinta**, en hexadecimal (64 caracteres). Siempre da lo mismo para el mismo texto |

**Settings** (los valores salen del `.env`, nunca del código):
- `FERNET_KEYS`: **lista** de claves Fernet. La primera es la actual y las demás son viejas, que solo sirven para descifrar.
- `DNI_HMAC_KEY`: la clave del índice ciego. Es otra clave, no una de las de Fernet.
- Si falta alguna, la aplicación **no arranca** (fail fast).
- Las funciones leen los settings **cada vez que se llaman**, no una sola vez al importar el módulo. Si no, la rotación de claves y los tests no funcionan.

**Modelo `Usuario`:**
- Elimina el campo `dni`.
- `dni_cifrado`: texto, puede estar vacío.
- `dni_hash`: texto de 64 caracteres, **único**, y **nulo** para los usuarios sin DNI.
- `set_dni(dni)`: valida que sean exactamente 8 dígitos (si no, `ValueError`) y llena los dos campos. **No guarda**: el `save()` lo hace quien lo llama.
- `get_dni()`: devuelve el DNI descifrado, o `None` si no tiene.
- `Usuario.objects.por_dni(dni)`: devuelve el usuario con ese DNI, o `None`. Ojo: el manager de un usuario personalizado tiene que seguir teniendo `create_user`.

**Reglas:**
- El DNI **nunca** aparece en ninguna respuesta de la API ni en un log.
- La clave **nunca** se guarda en la base de datos ni en el repo. Agrega las dos variables al `.env.example`, **sin valores reales**.

### 6.2 Preguntas antes de programar (respóndelas en el chat)
1. ¿Por qué la contraseña se **hashea** y el DNI se **cifra**? ¿Qué pasaría si el DNI se hasheara?
2. Fernet cifra el mismo DNI dos veces y da **dos tokens distintos**. ¿Por qué eso es bueno? ¿Qué problema te trae con el `unique` y con la búsqueda?
3. ¿Por qué el índice ciego usa **HMAC con una clave** y no un SHA-256 simple del DNI? Pista: ¿cuántos DNI posibles hay?
4. Un atacante se lleva **solo** el volcado de la base de datos. ¿Qué obtiene? ¿Y si además entra al servidor y lee el `.env`?
5. Se filtró la clave Fernet actual. ¿Qué haces, paso a paso?
6. ¿Por qué `dni_hash` es **nulo** y no un texto vacío para los usuarios sin DNI?

### 6.3 Tests
```powershell
venv\Scripts\python -m pytest tests -q
```

### Checklist antes de decir "listo"
- [ ] Respondiste las 6 preguntas
- [ ] Las claves se generaron con `Fernet.generate_key()` y `secrets`, y están solo en el `.env`
- [ ] En pgAdmin, la columna `dni_cifrado` no muestra ningún DNI legible
- [ ] Bonus: una migración de datos (`RunPython`) que cifre los DNI que ya existían, en 3 pasos: agregar los campos nuevos, cifrar, borrar el viejo
- [ ] Los tests de `tests/test_fase6_visible.py` pasan, y los de las fases 1 a 5 siguen pasando
#   B B V A _ P r a c t i c a  
 