
import json
import urllib.request
import urllib.error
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


def sufficient_facts(item):
    """Evita enviar títulos ou descrições que repetem o título à API."""
    title = re.sub(r"\W+", "", item.get("title", "").lower())
    summary = item.get("summary", "").strip()
    normalized = re.sub(r"\W+", "", summary.lower())
    return (len(summary) >= 180 and bool(normalized)
            and normalized not in title and title not in normalized)


def generate_article(item):
    if not API_KEY:
        return ""
    title = item.get("title", "")
    summary = item.get("summary", "")
    if not sufficient_facts(item):
        return ""
    prompt = (
        "Redige em português europeu um texto jornalístico ORIGINAL e conciso "
        "apenas com os factos fornecidos. Não inventes factos, contexto, "
        "declarações ou números. Não copies frases da fonte. "
        "Se a informação não for suficiente para um texto útil e factual, "
        "responde exatamente INSUFICIENTE. Não afirmes que leste o artigo original. "
        "Escreve no máximo três parágrafos.\n\n"
        f"Título: {title}\nDescrição RSS: {summary}\nFonte: {item.get('source', '')}"
    )
    payload = json.dumps({
        "model": MODEL,
        "instructions": "És um editor jornalístico rigoroso. Não inventes informação.",
        "input": prompt,
        "max_output_tokens": 500
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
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
        parts = []
        for output in data.get("output", []):
            for block in output.get("content", []):
                if block.get("type") == "output_text":
                    parts.append(block.get("text", ""))
        result = "\n".join(parts).strip()
        if result.upper().startswith("INSUFICIENTE") or len(result) < 180:
            return ""
        return result[:5000]
    except urllib.error.HTTPError as error:
        # Regista o estado, mas nunca revela a chave de API.
        print("Falha na API OpenAI (HTTP):", error.code)
        return ""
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

print("Chave OPENAI_API_KEY disponível:", bool(API_KEY))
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
    attempted = 0
    articles_created = 0
    insufficient = 0
    for item in current:
        item["article"] = previous_articles.get(item.get("url"), "")
        if item["article"]:
            continue
        if not sufficient_facts(item):
            insufficient += 1
            continue
        if API_KEY and attempted < 2:
            attempted += 1
            item["article"] = generate_article(item)
            if item["article"]:
                articles_created += 1

    print(name, "sem factos suficientes:", insufficient,
          "pedidos à API:", attempted,
          "artigos novos:", articles_created)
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



    
