"""Búsqueda sobre registros ya acotados a las delegaciones del perfil."""
import unicodedata


def normalize(text):
    return ''.join(c for c in unicodedata.normalize("NFD", str(text or "").casefold())
                   if not unicodedata.combining(c))


def matching(queryset, query, prefix, *fields):
    words = normalize(query[:100]).split()
    if not words:
        return queryset
    # Conservar la misma semántica de acentos en SQLite y MariaDB.
    rows = queryset.order_by().values_list("pk", *fields).iterator(chunk_size=500)
    ids = []
    for pk, *values in rows:
        line = normalize(f"{prefix}-{pk:05d} " + " ".join(str(v or "") for v in values))
        if all(word in line for word in words):
            ids.append(pk)
    return queryset.filter(pk__in=ids)
