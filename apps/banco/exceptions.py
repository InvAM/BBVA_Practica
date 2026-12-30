

class ErrorBanco(Exception):
    """Base de los errores de negocio del banco """

class MontoInvalido(ErrorBanco):
    pass

class CuentaNoEncontrada(ErrorBanco):
    pass

class MismaCuenta(ErrorBanco):
    pass

class SaldoInsuficiente(ErrorBanco):
    pass

class ConflictoIdempotencia(ErrorBanco):
    pass
