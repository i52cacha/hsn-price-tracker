import json
import os
import re
import smtplib
from email.message import EmailMessage
import requests

URL = "https://www.hsnstore.com/marcas/sport-series/evowhey-protein"
FORMATO_BUSCADO = "2kg"
SABOR_BUSCADO = "vainilla"
PRECIO_OBJETIVO = 55.00

EMAIL_DESTINO = os.environ["EMAIL_DESTINO"]
EMAIL_REMITENTE = os.environ["EMAIL_REMITENTE"]
EMAIL_PASSWORD = os.environ["EMAIL_PASSWORD"]


def normalizar(texto: str) -> str:
    return re.sub(r"\s+", "", texto.lower())


def extraer_objeto_envolvente(html: str, pos_clave: int) -> dict | None:
    """Retrocede buscando el '{' de apertura que contiene 'optionPrices' y decodifica el JSON."""
    decoder = json.JSONDecoder()
    # Buscar posibles llaves '{' hacia atrás (en un rango razonable)
    limite = max(0, pos_clave - 200000)
    pos = pos_clave
    while pos > limite:
        pos = html.rfind("{", limite, pos)
        if pos == -1:
            break
        try:
            obj, _ = decoder.raw_decode(html[pos:])
            if (
                isinstance(obj, dict)
                and "optionPrices" in obj
                and "attributes" in obj
                and "index" in obj
            ):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def obtener_precios_variantes(url: str) -> list[dict]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "es-ES,es;q=0.9",
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    html = resp.text

    resultados = []
    vistas = set()

    for m in re.finditer(r'"optionPrices"\s*:\s*\{', html):
        config = extraer_objeto_envolvente(html, m.start())
        if not config:
            continue

        precios = config.get("optionPrices", {})
        atributos = config.get("attributes", {})

        id_a_etiqueta = {}
        for attr in atributos.values():
            if isinstance(attr, dict):
                for opt in attr.get("options", []):
                    id_a_etiqueta[str(opt.get("id"))] = str(opt.get("label", ""))

        for prod_id, attr_map in config.get("index", {}).items():
            if not isinstance(attr_map, dict):
                continue
            etiquetas = [id_a_etiqueta.get(str(val), "") for val in attr_map.values()]
            variante_str = " - ".join(filter(None, etiquetas))
            precio_raw = (
                precios.get(prod_id, {}).get("finalPrice", {}).get("amount")
            )
            if precio_raw is not None:
                clave_unica = (prod_id, round(float(precio_raw), 2))
                if clave_unica not in vistas:
                    vistas.add(clave_unica)
                    resultados.append(
                        {
                            "id": prod_id,
                            "variante": variante_str,
                            "precio": round(float(precio_raw), 2),
                        }
                    )

    return resultados


def enviar_alerta(coincidencias: list[dict]) -> None:
    precio_min = min(c["precio"] for c in coincidencias)
    lineas = [f"- {c['variante']}: {c['precio']:.2f} €" for c in coincidencias]
    cuerpo = (
        f"¡Alerta de precio en HSN!\n\n"
        f"Se ha detectado Evowhey Protein ({FORMATO_BUSCADO}, {SABOR_BUSCADO}) "
        f"por debajo o igual a tu objetivo ({PRECIO_OBJETIVO:.2f} €):\n\n"
        + "\n".join(lineas)
        + f"\n\nEnlace directo: {URL}"
    )

    msg = EmailMessage()
    msg["Subject"] = f"HSN Alerta: Evowhey 2Kg Vainilla a {precio_min:.2f} €"
    msg["From"] = EMAIL_REMITENTE
    msg["To"] = EMAIL_DESTINO
    msg.set_content(cuerpo)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(EMAIL_REMITENTE, EMAIL_PASSWORD)
        smtp.send_message(msg)


if __name__ == "__main__":
    variantes = obtener_precios_variantes(URL)
    print(f"Total variantes extraídas: {len(variantes)}")

    objetivo_lista = [
        v
        for v in variantes
        if FORMATO_BUSCADO in normalizar(v["variante"])
        and SABOR_BUSCADO in normalizar(v["variante"])
    ]
    print(
        f"Variantes que coinciden con '{FORMATO_BUSCADO}' + '{SABOR_BUSCADO}': {len(objetivo_lista)}"
    )
    for v in objetivo_lista:
        print(f"  -> {v['variante']} (ID {v['id']}): {v['precio']:.2f} €")

    coincidencias = [v for v in objetivo_lista if v["precio"] <= PRECIO_OBJETIVO]

    if coincidencias:
        print("¡Precio objetivo alcanzado! Enviando correo...")
        enviar_alerta(coincidencias)
        print("Correo enviado correctamente.")
    else:
        print("No hay variantes por debajo del precio objetivo.")
