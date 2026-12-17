"""IP del cliente detras de un proxy (TASK-035, H-3 / NFR-005).

Cada proxy AGREGA al final de X-Forwarded-For la IP desde la que recibio la
peticion; todo lo que va antes lo pudo escribir el cliente. Por eso se cuenta
desde el final. `request.client` no sirve: con `--forwarded-allow-ips='*'`
uvicorn pone ahi la PRIMERA IP de la cabecera.
"""

from fastapi import Request


def ip_cliente(request: Request, proxies_de_confianza: int) -> str:
    cadena = [
        ip.strip()
        for ip in ",".join(request.headers.getlist("x-forwarded-for")).split(",")
        if ip.strip()
    ]
    if len(cadena) >= proxies_de_confianza:
        return cadena[-proxies_de_confianza]
    return request.client.host if request.client else "desconocida"
