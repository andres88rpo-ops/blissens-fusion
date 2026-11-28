"""Claves y sesiones.

PARA PRINCIPIANTES: nunca se guarda la clave tal como la escribe la persona. Se guarda una versión
"revuelta" (cifrada) de la que no se puede sacar la clave original. Al iniciar sesión se revuelve
lo que escribió la persona y se compara con lo guardado: si coinciden, la clave es correcta.

- Las claves se guardan cifradas con PBKDF2-SHA256 y sal aleatoria (nunca en texto plano).
- Cada ingreso crea un token aleatorio que el navegador manda en cada petición.
"""
import hashlib
import hmac
import os
import re
import secrets

ITERACIONES = 120_000


def cifrar_clave(clave: str) -> str:
    sal = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), sal, ITERACIONES)
    return f"pbkdf2${ITERACIONES}${sal.hex()}${h.hex()}"


def verificar_clave(clave: str, guardada: str) -> bool:
    try:
        _, it, sal, h = guardada.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), int(it))
        return hmac.compare_digest(calc.hex(), h)
    except (ValueError, AttributeError):
        return False


def nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def solo_digitos(t: str) -> str:
    return re.sub(r"\D", "", t or "")
