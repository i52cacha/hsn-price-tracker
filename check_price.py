import json
import os
import re
import smtplib
from email.message import EmailMessage
import requests
from bs4 import BeautifulSoup

URL = "https://www.hsnstore.com/marcas/sport-series/evowhey-protein"
FORMATO_BUSCADO = "2kg"
SABOR_BUSCADO = "vainilla"
PRECIO_OBJETIVO = 55.00

EMAIL_DESTINO = os.environ["EMAIL_DESTINO"]
EMAIL_REMITENTE = os.environ["EMAIL_REMITENTE"]
EMAIL_PASSWORD = os.environ["EMAIL_PASSWORD"]


def normalizar(texto: str) -> str:
    return re.sub(r"\s+", "", texto.lower())


def extraer_objeto_json(texto: str, clave: str) -> dict | None:
    """Extrae un objeto JSON completo respetando llaves anidadas."""
    match = re.search(rf'"{clave}"\s*:\s*\{{', texto)
    if not match:
        match = re.search(rf"{clave}\s*=\s*\{{", texto)
    if not match:
        return None
    inicio = match.end() - 1
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(texto[inicio:])
        return obj
    except json.JSONDecodeError as e:
        print(f"Error decodificando {clave}: {e}")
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
    print(f"HTTP Status: {resp.status_code} | Longitud HTML: {len(resp.text)}")
    resp.raise_for_status()
    html = resp.text

    # 1. Intentar con jsonConfig o spConfig usando raw_decode
    config = extraer_objeto_json(html, "jsonConfig") or extraer_objeto_json(html, "spConfig")

    resultados = []
    if config:
        print("Se encontró bloque de configuración Magento.")
        precios = config.get("optionPrices", {})
        atributos = config.get("attributes", {})

        id_a_etiqueta = {}
        for attr in atributos.values():
            for opt in attr.get("options", []):
                id_a_etiqueta[str(opt["id"])] = opt["label"]

        for prod_id, attr_map in config.get("index", {}).items():
            etiquetas = [id_a_etiqueta.get(str(val), "") for val in attr_map.values()]
            precio_final = precios.get(prod_id, {}).get("finalPrice", {}).get("amount")
            if precio_final is not None:
                resultados.append(
                    {
                        "variante": " - ".join(filter(None, etiquetas)),
                        "precio": float(precio_final),
                    }
                )
        if resultados:
            return resultados

    # 2. Fallback: revisar etiquetas HTML visibles
    print("No se extrajeron variantes del JSON. Probando fallback HTML...")
    soup = BeautifulSoup(html, "html.parser")
    for item in soup.select("[data-price-amount]"):
        try:
            precio = float(item["data-price-amount"])
            texto = item.parent.get_text(" ", strip=True) if item.parent else ""
            resultados.append({"variante": texto[:80], "precio": precio})
        except ValueError:
            continue

    return resultados


def enviar_alerta(coincidencias: list[dict]) -> None:
    precio_min = min(c["precio"] for c in coincidencias)
    lineas = [f"- {c['variante']}: {c['precio']:.2f} €" for c in coincidencias]
    cuerpo = (
        f"¡Alerta de precio en HSN!\n\n"
        f"Se ha detectado Evowhey Protein ({FORMATO_BUSCADO}, {SABOR_BUSCADO}) "
        f"por debajo de tu objetivo ({PRECIO_OBJETIVO:.2f} €):\n\n"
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
    for v in variantes[:10]:
        print("  Muestra:", v)

    coincidencias = [
        v
        for v in variantes
        if FORMATO_BUSCADO in normalizar(v["variante"])
        and SABOR_BUSCADO in normalizar(v["variante"])
        and v["precio"] <= PRECIO_OBJETIVO
    ]

    if coincidencias:
        print("Coincidencias encontradas:", coincidencias)
        enviar_alerta(coincidencias)
    else:
        print("No hay variantes por debajo del precio objetivo.")
