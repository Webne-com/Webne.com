
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import html
import re
import datetime
import os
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

MEDIA = "{http://search.yahoo.com/mrss/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"


def valid_image(url):
    """Aceita apenas URLs HTTPS de imagens, nunca SVGs ou data URLs."""
    if not isinstance(url, str):
        return ""
    url = html.unescape(url.strip())
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    if re.search(r"\.svg(?:$|[?#])", parsed.path, re.I):
        return ""
    return url


def get_image(entry):
    """Extrai imagens explicitamente presentes no RSS, sem copiar páginas externas."""
    candidates = []
    for tag in (MEDIA + "content", MEDIA + "thumbnail", "enclosure"):
        for node in entry.findall(tag):
            kind = node.get("type", "")
            if kind and not kind.lower().startswith("image/"):
                continue
            candidates.append(node.get("url", ""))
    for tag in ("description", CONTENT + "encoded"):
        description = entry.findtext(tag) or ""
        candidates.extend(re.findall(r"<img\b[^>]*\bsrc=[\"']([^\"']+)", html.unescape(description), re.I))
    for candidate in candidates:
        url = valid_image(candidate)
        if url:
            return url
    return ""

# Opcional: geração de artigos originais com API configurada no GitHub Secrets.
# Sem OPENAI_API_KEY, não inventa artigos: mantém apenas o resumo do RSS.
API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")


def generate_article(item):
    if not API_KEY:
        return ""
    title = item.get("title", "")
    summary = item.get("summary", "")
    # Títulos isolados e descrições curtas não permitem um artigo fiável.
    if len(summary) < 220:
        return ""
    prompt = (
        "Escreve um artigo jornalístico ORIGINAL em português europeu, "
        "baseado EXCLUSIVAMENTE nos factos presentes nos dados fornecidos. "
        "Não inventes datas, números, citações, declarações, locais ou contexto. "
        "Não reproduzas o texto original. Se os dados forem insuficientes "
        "para um artigo informativo, responde exatamente INSUFICIENTE. "
        "Evita especulação e opinião. Usa 2 a 5 parágrafos claros. "
        "Não digas que consultaste a notícia integral.\n\n"
        f"Título: {title}\nResumo disponível: {summary}\n"
        f"Fonte identificada: {item.get('source', '')}"
    )
    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "És um editor cuidadoso. Nunca inventes factos."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 600
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": "Bearer " + API_KEY,
            "Content-Type": "application/json"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as response:
            data = json.loads(response.read())
        result = data["choices"][0]["message"]["content"].strip()
        if result.upper().startswith("INSUFICIENTE") or len(result) < 200:
            return ""
        return result[:5000]
    except Exception as error:
        print("Artigo indisponível:", type(error).__name__)
        return ""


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
                "image": get_image(entry)
            })

        if not current:
            current = old.get(code, [])[:10]

        print(name, len(current))

    except Exception as error:
        print(name, "falha:", type(error).__name__)
        current = old.get(code, [])[:10]

    # Conserva fotografias reais antigas apenas para a mesma notícia.
    previous_images = {
        item.get("url"): valid_image(item.get("image"))
        for item in old.get(code, [])
        if item.get("url")
    }
    for item in current:
        if not valid_image(item.get("image")):
            item["image"] = previous_images.get(item.get("url"), "")

    previous_articles = {
        item.get("url"): item.get("article", "")
        for item in old.get(code, []) if item.get("url")
    }
    # Limita custos de API: no máximo 2 artigos novos por país por execução.
    generated = 0
    for item in current:
        item["article"] = previous_articles.get(item.get("url"), "")
        if not item["article"] and generated < 2 and API_KEY:
            item["article"] = generate_article(item)
            generated += 1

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

    
