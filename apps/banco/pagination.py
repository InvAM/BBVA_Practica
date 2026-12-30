from rest_framework.pagination import CursorPagination


class HistorialPaginacion(CursorPagination):
    ordering = ("-creada", "-id")