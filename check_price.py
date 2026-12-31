import re
import requests

URL = "https://www.hsnstore.com/marcas/sport-series/evowhey-protein"
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9",
}

resp = requests.get(URL, headers=headers, timeout=20)
html = resp.text
print(f"HTTP: {resp.status_code} | Longitud: {len(html)}")

# 1. Buscar apariciones de 54.99 o 54,99 en el HTML
matches_precio = list(re.finditer(r"54[.,]99", html))
print(f"\nApariciones de '54.99'/'54,99': {len(matches_precio)}")
for i, m in enumerate(matches_precio[:5]):
    inicio = max(0, m.start() - 180)
    fin = min(len(html), m.end() + 180)
    fragmento = html[inicio:fin].replace("\n", " ")
    print(f"  [{i+1}] ...{fragmento}...")

# 2. Buscar si aparecen los bloques típicos de datos estructurados
for clave in ["application/ld+json", "optionPrices", "finalPrice", "Vainilla", "vanilla", "2Kg", "2kg"]:
    count = len(re.findall(re.escape(clave), html, re.IGNORECASE))
    print(f"Clave '{clave}': {count} apariciones")
