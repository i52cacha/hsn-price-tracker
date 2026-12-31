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

print("=== 1. Muestra alrededor de 'optionPrices' ===")
m = re.search(r"optionPrices", html)
if m:
    inicio = max(0, m.start() - 200)
    fin = min(len(html), m.end() + 400)
    print(html[inicio:fin].replace("\n", " "))

print("\n=== 2. Muestra alrededor de 'finalPrice' ===")
for i, mf in enumerate(list(re.finditer(r"finalPrice", html))[:3]):
    inicio = max(0, mf.start() - 80)
    fin = min(len(html), mf.end() + 120)
    print(f"[{i+1}]", html[inicio:fin].replace("\n", " "))
