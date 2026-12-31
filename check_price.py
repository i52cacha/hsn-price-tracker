import json
import os
import re
import smtplib
from email.message import EmailMessage
import requests

PRODUCTOS = [
    {
        "nombre": "Evowhey Protein (2Kg, Vainilla)",
        "url": "https://www.hsnstore.com/marcas/sport-series/evowhey-protein",
        "formato": "2kg",
        "sabor": "vainilla",
        "exacto": True,  # Solo "Vainilla", excluye "Vainilla Caribeña", etc.
        "precio_objetivo": 53.00,
    },
    {
        "nombre": "Evowhey Protein Sin Edulcorantes (2Kg, Vainilla)",
        "url": "https://www.hsnstore.com/marcas/sport-series/evowhey-protein-sin-edulcorantes",
        "formato": "2kg",
        "sabor": "vainilla",
        "exacto": True,  # <-- Cambiado de False a True
        "precio_objetivo": 53.00,
    },
    {
        "nombre": "Crema de arroz (3Kg, Sin sabor)",
        "url": "https://www.hsnstore.com/marcas/food-series/crema-de-arroz-1kg-sin-sabor",
        "formato": "3kg",
        "sabor": "sin sabor",
        "exacto": False,
        "precio_objetivo": 14.00,  # Cámbialo al precio que quieras esperar (ej. 13.50)
    },
]

EMAIL_DESTINO = os.environ["EMAIL_DESTINO"]
EMAIL_REMITENTE = os.environ["EMAIL_REMITENTE"]
EMAIL_PASSWORD = os.environ["EMAIL_PASSWORD"]


def normalizar(texto: str) -> str:
    return re.sub(r"[\s\-]+", "", texto.lower())


def extraer_objeto_envolvente(html: str, pos_clave: int) -> dict | None:
    decoder = json.JSONDecoder()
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
                            "etiquetas": etiquetas,
                            "variante": variante_str,
                            "precio": round(float(precio_raw), 2),
                        }
                    )

    return resultados


def coincide_sabor(etiquetas: list[str], sabor_buscado: str, exacto: bool) -> bool:
    sabor_norm = normalizar(sabor_buscado)
    for et in etiquetas:
        et_norm = normalizar(et)
        if exacto:
            if et_norm == sabor_norm:
                return True
        else:
            if sabor_norm in et_norm:
                return True
    return False


def enviar_alerta(alertas: list[dict]) -> None:
    secciones = []
    for alerta in alertas:
        lineas = [f"  - {c['variante']}: {c['precio']:.2f} €" for c in alerta["coincidencias"]]
        secciones.append(
            f"{alerta['nombre']} (objetivo <= {alerta['precio_objetivo']:.2f} €):\n"
            + "\n".join(lineas)
            + f"\n  Enlace: {alerta['url']}"
        )

    cuerpo = "¡Alerta de precios en HSN!\n\n" + "\n\n".join(secciones)

    msg = EmailMessage()
    msg["Subject"] = f"HSN Alerta: {len(alertas)} producto(s) por debajo del objetivo"
    msg["From"] = EMAIL_REMITENTE
    msg["To"] = EMAIL_DESTINO
    msg.set_content(cuerpo)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(EMAIL_REMITENTE, EMAIL_PASSWORD)
        smtp.send_message(msg)


if __name__ == "__main__":
    alertas_a_enviar = []

    for prod in PRODUCTOS:
        print(f"\n=== Revisando: {prod['nombre']} ===")
        variantes = obtener_precios_variantes(prod["url"])
        print(f"Total variantes extraídas: {len(variantes)}")

        formato_norm = normalizar(prod["formato"])
        objetivo_lista = [
            v
            for v in variantes
            if any(formato_norm in normalizar(e) for e in v["etiquetas"])
            and coincide_sabor(v["etiquetas"], prod["sabor"], prod["exacto"])
        ]

        print(f"Coincidencias de variante: {len(objetivo_lista)}")
        for v in objetivo_lista:
            print(f"  -> {v['variante']} (ID {v['id']}): {v['precio']:.2f} €")

        coincidencias = [
            v for v in objetivo_lista if v["precio"] <= prod["precio_objetivo"]
        ]
        if coincidencias:
            alertas_a_enviar.append(
                {
                    "nombre": prod["nombre"],
                    "url": prod["url"],
                    "precio_objetivo": prod["precio_objetivo"],
                    "coincidencias": coincidencias,
                }
            )

    if alertas_a_enviar:
        print("\n¡Precio objetivo alcanzado! Enviando correo...")
        enviar_alerta(alertas_a_enviar)
        print("Correo enviado correctamente.")
    else:
        print("\nNingún producto está por debajo de su precio objetivo.")
