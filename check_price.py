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

print("=== 1. Donde aparece 'optionPrices' como clave JSON ===")
matches_op = list(re.finditer(r'"optionPrices"\s*:\s*\{', html))
print(f"Total encontradas: {len(matches_op)}")
for i, m in enumerate(matches_op[:2]):
    inicio = max(0, m.start() - 120)
    fin = min(len(html), m.end() + 300)
    print(f"[{i+1}] ...{html[inicio:fin].replace(chr(10), ' ')}...")

print("\n=== 2. Bloques script con datos de 'Vainilla' y '2Kg' ===")
matches_precios = list(re.finditer(r'data-price-amount="(\d+\.\d+)"', html))
precios = sorted(set(round(float(m.group(1)), 2) for m in matches_precios))
print(f"Precios distintos en data-price-amount ({len(precios)}): {precios[:25]}")
print(f"Precios >= 40€: {[p for p in precios if p >= 40.0][:20]}")
