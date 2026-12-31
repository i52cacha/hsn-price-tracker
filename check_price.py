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


def extraer_option_configs(html: str) -> list[dict]:
    """Busca todos los objetos JSON que contengan 'optionPrices' e 'index'."""
    decoder = json.JSONDecoder()
    configs = []

    for m in re.finditer(r'"optionConfig"\s*:\s*\{', html):
        inicio = m.end() - 1
        try:
            obj, _ = decoder.raw_decode(html[inicio:])
            if isinstance(obj, dict) and "optionPrices" in obj and "attributes" in obj:
                configs.append(obj)
        except json.JSONDecodeError:
            continue

    return configs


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

    configs = extraer_option_configs(html)
    print(f"Bloques optionConfig encontrados: {len(configs)}")

    resultados = []
    for config in configs:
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
            precio_raw = (
                precios.get(prod_id, {}).get("finalPrice", {}).get("amount")
            )
            if precio_raw is not None:
                resultados.append(
                    {
                        "id": prod_id,
                        "variante": " - ".join(filter(None, etiquetas)),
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

    # Mostrar todas las variantes que coincidan con 2Kg + Vainilla
    objetivo_lista = [
        v
        for v in variantes
        if FORMATO_BUSCADO in normalizar(v["variante"])
        and SABOR_BUSCADO in normalizar(v["variante"])
    ]
    print(f"Variantes que coinciden con '{FORMATO_BUSCADO}' + '{SABOR_BUSCADO}': {len(objetivo_lista)}")
    for v in objetivo_lista:
        print(f"  -> {v['variante']} (ID {v['id']}): {v['precio']:.2f} €")

    coincidencias = [v for v in objetivo_lista if v["precio"] <= PRECIO_OBJETIVO]

    if coincidencias:
        print("¡Precio objetivo alcanzado! Enviando correo...")
        enviar_alerta(coincidencias)
        print("Correo enviado correctamente.")
    else:
        print("No hay variantes por debajo del precio objetivo.")
