
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import html
import re
import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "noticias.json"

countries = [
    ("mz", "Moçambique", "pt-MZ", "MZ"),
    ("pt", "Portugal", "pt-PT", "PT"),
    ("br", "Brasil", "pt-BR", "BR"),
    ("us", "Estados Unidos", "en-US", "US"),
    ("in", "Índia", "en-IN", "IN"),
    ("gb", "Reino Unido", "en-GB", "GB"),
    ("ca", "Canadá", "en-CA", "CA"),
    ("de", "Alemanha", "de-DE", "DE"),
    ("fr", "França", "fr-FR", "FR"),
    ("au", "Austrália", "en-AU", "AU"),
    ("jp", "Japão", "ja-JP", "JP"),
    ("za", "África do Sul", "en-ZA", "ZA"),
    ("cn", "China", "zh-CN", "CN"),
]

def clean(value):
    value = re.sub(r"<[^>]*>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()[:450]

def image_for_country(name):
    label = html.escape(name)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg"
    width="800" height="450" viewBox="0 0 800 450">
    <rect width="800" height="450" fill="#173b87"/>
    <rect x="0" y="320" width="800" height="130"
    fill="#1f4fd8"/>
    <circle cx="660" cy="110" r="95"
    fill="#ffffff" opacity="0.08"/>
    <text x="50" y="120" font-family="Arial"
    font-size="40" font-weight="bold" fill="white">
    NOTÍCIAS WEBNE</text>
    <text x="50" y="245" font-family="Arial"
    font-size="52" font-weight="bold" fill="white">
    {label}</text>
    <text x="50" y="390" font-family="Arial"
    font-size="24" fill="white">
    Imagem ilustrativa</text>
    </svg>"""
    return "data:image/svg+xml," + urllib.parse.quote(svg)

def get_image(entry, name):
    # Apenas imagens expressamente autorizadas
    # devem ser reutilizadas de fontes externas.
    return image_for_country(name)

old = {}

if OUT.exists():
    try:
        previous = json.loads(
            OUT.read_text(encoding="utf-8")
        )
        for item in previous.get("items", []):
            code = item.get("country")
            old.setdefault(code, []).append(item)
    except (OSError, ValueError, TypeError):
        pass

items = []

for code, name, lang, region in countries:
    current = []

    try:
        query = urllib.parse.quote(name)
        language = lang.split("-")[0]

        url = (
            "https://news.google.com/rss/search"
            f"?q={query}&hl={lang}&gl={region}"
            f"&ceid={region}:{language}"
        )

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urllib.request.urlopen(
            request, timeout=20
        ) as response:
            xml = response.read(1500000)

        feed = ET.fromstring(xml)

        for entry in feed.findall("./channel/item")[:10]:
            def val(tag):
                return (entry.findtext(tag) or "").strip()

            link = val("link")

            if not link.startswith("https://"):
                continue

            source = entry.find("source")

            current.append({
                "country": code,
                "title": clean(val("title")),
                "summary": clean(val("description")),
                "url": link,
                "date": val("pubDate"),
                "source": (
                    source.text
                    if source is not None and source.text
                    else "Google Notícias"
                ),
                "image": get_image(entry, name)
            })

        if not current:
            current = old.get(code, [])[:10]

        print(name, len(current))

    except Exception as error:
        print(name, "falha:", type(error).__name__)
        current = old.get(code, [])[:10]

    for item in current:
        if not item.get("image"):
            item["image"] = image_for_country(name)

    items.extend(current)

OUT.write_text(
    json.dumps(
        {
            "updated_at": datetime.datetime.now(
                datetime.timezone.utc
            ).isoformat(),
            "items": items
        },
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

print("Total de notícias:", len(items))
                   
