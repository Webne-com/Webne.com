
#!/usr/bin/env python3
"""Notícias Webne — atualização automática de notícias dos 13 países."""

import datetime as dt
import html
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "noticias.json"

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
MAX_API_REQUESTS = max(0, min(int(os.environ.get("MAX_ARTICLES_PER_RUN", "20")), 260))
MIN_FACT_CHARS = 180
MIN_ARTICLE_WORDS = 350
PER_CATEGORY = 3
GENERAL_LIMIT = 10

TOPICS = [
    "Política", "Desporto", "Economia", "Cultura",
    "Tecnologia", "Saúde", "Educação", "Mundo"
]

SEARCH_TERMS = {
    "pt": [
        "política governo eleições", "futebol desporto",
        "economia negócios", "cultura música cinema",
        "tecnologia inovação", "saúde medicina",
        "educação escolas", "notícias internacionais mundo"
    ],
    "en": [
        "politics government elections", "football sports",
        "economy business", "culture music cinema",
        "technology innovation", "health medicine",
        "education schools", "international world news"
    ],
    "de": [
        "Politik Regierung Wahlen", "Fußball Sport",
        "Wirtschaft Finanzen", "Kultur Musik Kino",
        "Technologie Innovation", "Gesundheit Medizin",
        "Bildung Schulen", "internationale Nachrichten Welt"
    ],
    "fr": [
        "politique gouvernement élections", "football sport",
        "économie entreprises", "culture musique cinéma",
        "technologie innovation", "santé médecine",
        "éducation écoles", "actualités internationales monde"
    ],
    "ja": [
        "政治 選挙 政府", "スポーツ サッカー",
        "経済 ビジネス", "文化 音楽 映画",
        "技術 テクノロジー", "健康 医療",
        "教育 学校", "国際 世界 ニュース"
    ],
    "zh": [
        "政治 政府 选举", "体育 足球",
        "经济 商业", "文化 音乐 电影",
        "科技 技术", "健康 医疗",
        "教育 学校", "国际 世界 新闻"
    ]
}

COUNTRIES = [
    ("mz", "Moçambique", "pt-MZ", "MZ", [
        ("RFI África", "https://www.rfi.fr/pt/%C3%A1frica/rss")
    ]),
    ("pt", "Portugal", "pt-PT", "PT", [
        ("RTP Notícias", "https://www.rtp.pt/noticias/rss/pais"),
        ("RTP Economia", "https://www.rtp.pt/noticias/rss/economia"),
        ("RTP Desporto", "https://www.rtp.pt/noticias/rss/desporto")
    ]),
    ("br", "Brasil", "pt-BR", "BR", [
        ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"),
        ("G1 Brasil", "https://g1.globo.com/rss/g1/")
    ]),
    ("us", "Estados Unidos", "en-US", "US", [
        ("NPR News", "https://feeds.npr.org/1001/rss.xml"),
        ("NPR National", "https://feeds.npr.org/1003/rss.xml")
    ]),
    ("in", "Índia", "en-IN", "IN", [
        ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
        ("Indian Express", "https://indianexpress.com/section/india/feed/")
    ]),
    ("gb", "Reino Unido", "en-GB", "GB", [
        ("BBC UK", "https://feeds.bbci.co.uk/news/uk/rss.xml")
    ]),
    ("ca", "Canadá", "en-CA", "CA", [
        ("CBC Canada", "https://www.cbc.ca/cmlink/rss-canada"),
        ("Global News Canada", "https://globalnews.ca/feed/")
    ]),
    ("de", "Alemanha", "de-DE", "DE", [
        ("DW Alemanha", "https://rss.dw.com/rdf/rss-de-all"),
        ("Tagesschau", "https://www.tagesschau.de/xml/rss2")
    ]),
    ("fr", "França", "fr-FR", "FR", [
        ("France 24", "https://www.france24.com/fr/france/rss")
    ]),
    ("au", "Austrália", "en-AU", "AU", [
        ("ABC Australia", "https://www.abc.net.au/news/feed/51120/rss.xml")
    ]),
    ("jp", "Japão", "ja-JP", "JP", [
        ("NHK World", "https://www3.nhk.or.jp/rss/news/cat0.xml"),
        ("Japan Times", "https://www.japantimes.co.jp/feed/"),
        ("Nippon.com", "https://www.nippon.com/en/rss/")
    ]),
    ("za", "África do Sul", "en-ZA", "ZA", [
        ("News24", "https://feeds.news24.com/articles/news24/TopStories/rss"),
        ("SABC News", "https://www.sabcnews.com/sabcnews/feed/"),
        ("Daily Maverick", "https://www.dailymaverick.co.za/feed/"),
        ("BBC África", "https://feeds.bbci.co.uk/news/world/africa/rss.xml"),
        ("GroundUp", "https://groundup.org.za/rss/")
    ]),
    ("cn", "China", "zh-CN", "CN", [
        ("China Daily", "https://www.chinadaily.com.cn/rss/china_rss.xml"),
        ("China Daily Global", "https://www.chinadaily.com.cn/rss/world_rss.xml"),
        ("CGTN", "https://www.cgtn.com/subscribe/rss/section/china.xml")
    ])
]

MEDIA = "{http://search.yahoo.com/mrss/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
ATOM = "{http://www.w3.org/2005/Atom}"


def clean(value, limit=2000):
    value = html.unescape(value or "")
    value = re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>",
        " ", value, flags=re.I | re.S
    )
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()[:limit]


def image_url(url):
    if not isinstance(url, str):
        return ""
    url = html.unescape(url.strip())
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    if re.search(r"\.svg(?:$|[?#])", parsed.path, re.I):
        return ""
    return url


def find_image(entry):
    candidates = []

    for tag in (MEDIA + "content", MEDIA + "thumbnail", "enclosure"):
        for node in entry.findall(".//" + tag):
            typ = node.get("type", "")
            if not typ or typ.startswith("image/"):
                candidates.append(node.get("url", "") or node.get("href", ""))

    for tag in ("description", CONTENT + "encoded", "summary", ATOM + "content"):
        raw = html.unescape(entry.findtext(tag) or "")
        candidates += re.findall(
            r'<img\b[^>]*\bsrc=["\']([^"\']+)',
            raw, re.I
        )
        candidates += re.findall(
            r'<img\b[^>]*\b(?:data-src|data-original)=["\']([^"\']+)',
            raw, re.I
        )

    return next(
        (url for candidate in candidates if (url := image_url(candidate))),
        ""
    )


def article_image(url):
    """Procura a imagem indicada pela página original da notícia."""
    host = urllib.parse.urlparse(url).hostname or ""

    if not host or host.endswith("google.com") or host.endswith("googleusercontent.com"):
        return ""

    class MetaParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.found = ""

        def handle_starttag(self, tag, attrs):
            if tag != "meta" or self.found:
                return

            attributes = dict(attrs)
            prop = attributes.get("property", "").lower()
            name = attributes.get("name", "").lower()

            if prop in ("og:image", "og:image:url") or name == "twitter:image":
                self.found = urllib.parse.urljoin(
                    url, attributes.get("content", "")
                )

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; NoticiasWebne/2.0)"}
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            if "text/html" not in response.headers.get("Content-Type", "").lower():
                return ""
            page = response.read(180000).decode("utf-8", "replace")

        parser = MetaParser()
        parser.feed(page)
        return image_url(parser.found)
    except Exception:
        return ""



def publisher_url(url):
    """Tenta seguir um redirecionamento Google Notícias até ao editor original.

    Alguns links Google são páginas intermediárias e não podem ser resolvidos;
    nesses casos não se inventa nem associa uma imagem de outra notícia.
    """
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ("news.google.com", "www.news.google.com"):
        return url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as response:
            final = response.geturl()
        final_host = urllib.parse.urlparse(final).hostname or ""
        if final.startswith("https://") and final_host not in (
            "news.google.com", "www.news.google.com", "google.com", "www.google.com"
        ):
            return final
    except Exception:
        pass
    return ""

def download(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "NoticiasWebne/2.0 (+https://noticiaswebne.com)"}
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.read(1_500_000)


def parse_feed(xml, code, source_name):
    root = ET.fromstring(xml)
    entries = root.findall("./channel/item")

    if not entries:
        entries = root.findall(ATOM + "entry")
    if not entries:
        entries = root.findall(".//{http://purl.org/rss/1.0/}item")
    if not entries:
        entries = root.findall("./item")

    output = []

    for entry in entries[:25]:
        def val(*tags):
            for tag in tags:
                txt = entry.findtext(tag)
                if txt:
                    return txt.strip()
            return ""

        link = val("link")

        if not link:
            node = entry.find(ATOM + "link")
            link = node.get("href", "") if node is not None else ""

        if not link.startswith("https://"):
            continue

        title = clean(val("title", ATOM + "title"), 300)
        summary = clean(
            val(CONTENT + "encoded", "description", "summary",
                ATOM + "summary", ATOM + "content")
        )

        source_node = entry.find("source")
        source = (
            (source_node.text or "").strip()
            if source_node is not None else source_name
        )

        if not title:
            continue

        output.append({
            "country": code,
            "title": title,
            "summary": summary[:1000],
            "url": link,
            "date": val("pubDate", ATOM + "updated", ATOM + "published"),
            "source": source or source_name,
            "image": find_image(entry)
        })

    return output


def google_feed(query, lang, region):
    language = lang.split("-")[0]
    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=" + lang
        + "&gl=" + region
        + "&ceid=" + region + ":" + language
    )
    return "Google Notícias", url


def normalize(value):
    value = unicodedata.normalize("NFKD", value.lower())
    return "".join(c for c in value if not unicodedata.combining(c))


CATEGORY_WORDS = {
    "Desporto": r"\b(futebol|football|soccer|sport|sports|desporto|desportos|treinador|atleta|atletas|campeonato|championship|liga|league|jogador|jogadores|partida|match|torneio|tournament|basketball|cricket|tennis|rugby|sportarten|fußball|fussball|deporte|スポーツ|サッカー|体育|足球)\b",
    "Política": r"\b(politica|politics|politique|politik|governo|government|gouvernement|regierung|eleicoes|eleicao|elections|election|presidente|president|parlamento|parliament|congresso|congress|ministro|minister|politician|政治|选举|政府)\b",
    "Economia": r"\b(economia|economy|economic|economics|economique|wirtschaft|negocios|business|empresas|company|companies|mercado|markets|inflacao|inflation|banco|bank|financas|finance|financeiro|precos|prices|poupancas|経済|经济)\b",
    "Tecnologia": r"\b(tecnologia|technology|technologie|tecnologico|software|internet|digital|inteligencia artificial|artificial intelligence|cybersecurity|ciberseguranca|innovation|inovacao|科技|技术|技術|テクノロジー)\b",
    "Saúde": r"\b(saude|health|sante|gesundheit|hospital|hospitais|medicina|medicine|medical|doenca|disease|vaccine|vacina|medecine|健康|医疗|医療)\b",
    "Educação": r"\b(educacao|education|educacion|bildung|escola|escolas|school|schools|universidade|university|universite|universitat|professores|teachers|students|estudantes|教育|学校)\b",
    "Cultura": r"\b(cultura|culture|kultur|musica|music|musik|cinema|film|filme|filmes|festival|festivais|artes|artista|artist|literatura|literature|livro|books|teatro|theatre|theater|文化|音乐|音楽|映画)\b",
    "Mundo": r"\b(mundo|world|international|internacional|internationale|welt|global|diplomacia|diplomacy|外交|国际|世界|国際)\b"
}


def classify(item, suggested=None):
    title = normalize(item.get("title", ""))

    for name in (
        "Desporto", "Política", "Economia", "Tecnologia",
        "Saúde", "Educação", "Cultura", "Mundo"
    ):
        if re.search(CATEGORY_WORDS[name], title, re.I):
            return name

    return suggested if suggested in TOPICS else "Outras"


def enough_facts(item):
    title = re.sub(r"\W+", "", item["title"].lower())
    summary = re.sub(r"\W+", "", item["summary"].lower())
    return (
        len(item["summary"]) >= MIN_FACT_CHARS
        and summary not in title
        and title not in summary
    )


def generate(item):
    prompt = (
        "Escreve em português europeu um texto jornalístico ORIGINAL, "
        "com pelo menos 350 palavras, dividido em parágrafos claros, "
        "somente com factos explícitos no título "
        "e descrição RSS abaixo. Não inventes números, datas, citações, "
        "contexto ou acontecimentos. Não copies frases longas do texto "
        "de origem. Se não houver informação suficiente, responde apenas "
        "INSUFICIENTE. Não afirmes que leste a notícia integral.\n\n"
        f"Título: {item['title']}\n"
        f"Descrição: {item['summary']}\n"
        f"Fonte: {item['source']}"
    )

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "systemInstruction": {"parts": [{"text": "És um editor rigoroso. Nunca inventes factos."}]},
        "generationConfig": {"maxOutputTokens": 1800, "temperature": 0.2}
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + urllib.parse.quote(MODEL, safe="")
        + ":generateContent",
        data=body,
        headers={
            "x-goog-api-key": API_KEY,
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            data = json.load(response)

        output = "\\n".join(
            part.get("text", "")
            for candidate in data.get("candidates", [])
            for part in candidate.get("content", {}).get("parts", [])
            if isinstance(part, dict)
        ).strip()

        if output.upper().startswith("INSUFICIENTE") or len(output.split()) < MIN_ARTICLE_WORDS:
            return ""

        return output

    except urllib.error.HTTPError as exc:
        print("API HTTP:", exc.code, "(sem revelar segredos)")
    except Exception as exc:
        print("API erro:", type(exc).__name__)

    return ""


try:
    old_data = (
        json.loads(OUT.read_text(encoding="utf-8"))
        if OUT.exists() else {}
    )
except (OSError, ValueError):
    old_data = {}

old_by_country = {}

for item in old_data.get("items", []):
    old_by_country.setdefault(item.get("country"), []).append(item)

old_by_url = {
    item.get("url"): item
    for item in old_data.get("items", [])
    if item.get("url")
}

print("Chave GEMINI_API_KEY disponível:", bool(API_KEY))

items = []
requests = 0
articles = 0
insufficient = 0

for code, name, lang, region, feeds in COUNTRIES:
    collected = []
    seen = set()
    counts = {topic: 0 for topic in TOPICS}

    def add_item(item, suggested=None, limit=None):
        url = item.get("url", "")

        if not url or url in seen:
            return False

        item["category"] = classify(item, suggested)

        if limit is not None and counts.get(item["category"], 0) >= limit:
            return False

        seen.add(url)
        collected.append(item)

        if item["category"] in counts:
            counts[item["category"]] += 1

        return True

    for source, url in feeds:
        try:
            for item in parse_feed(download(url), code, source):
                if code == "za" and source == "BBC África":
                    subject = (item.get("title", "") + " " + item.get("summary", "")).lower()
                    if not re.search(r"south africa|south african|johannesburg|cape town|pretoria|ramaphosa|anc\b|springboks|durban", subject):
                        continue
                add_item(item, limit=PER_CATEGORY)
        except Exception as exc:
            print(name, source, "RSS indisponível:", type(exc).__name__, str(exc)[:100])

    language = lang.split("-")[0]

    for topic, terms in zip(
        TOPICS, SEARCH_TERMS.get(language, SEARCH_TERMS["en"])
    ):
        if counts[topic] >= PER_CATEGORY:
            continue

        source, url = google_feed(name + " " + terms, lang, region)

        try:
            for item in parse_feed(download(url), code, source):
                if counts[topic] >= PER_CATEGORY:
                    break

                if classify(item, topic) != topic:
                    continue

                add_item(item, topic, PER_CATEGORY)

        except Exception as exc:
            print(name, topic, "RSS indisponível:", type(exc).__name__, str(exc)[:100])

    source, url = google_feed(name, lang, region)

    try:
        for item in parse_feed(download(url), code, source):
            if len(collected) >= GENERAL_LIMIT + len(TOPICS) * PER_CATEGORY:
                break
            add_item(item)
    except Exception as exc:
        print(name, "RSS geral indisponível:", type(exc).__name__)

    for old in old_by_country.get(code, []):
        if not collected or (
            len(collected) < GENERAL_LIMIT
            and old.get("url") not in seen
        ):
            add_item(dict(old), old.get("category"))

    new_for_country = 0
    image_lookups = 0
    unresolved_google = 0
    max_image_lookups = 20 if code in ("jp", "za") else 12
    feed_images = sum(bool(image_url(x.get("image"))) for x in collected)

    for item in collected:
        prev = old_by_url.get(item.get("url"), {})

        item["image"] = (
            image_url(item.get("image"))
            or image_url(prev.get("image"))
        )

        if not item["image"] and image_lookups < max_image_lookups:
            image_lookups += 1
            resolved = publisher_url(item["url"])
            if resolved:
                item["image"] = article_image(resolved)
            elif "news.google.com" in item["url"]:
                unresolved_google += 1

        item["article"] = prev.get("article", "")
        item["article_origin"] = prev.get("article_origin", "")
        # Artigos antigos continuam disponíveis. Os resumos podem ser
        # desenvolvidos pelo Gemini numa execução posterior.
        if item["article"] and not item["article_origin"]:
            item["article_origin"] = "gemini"

    print(
        name,
        "notícias:", len(collected),
        "categorias:", {k: v for k, v in counts.items() if v},
        "com imagens:", sum(bool(x.get("image")) for x in collected),
        "imagens diretas RSS:", feed_images,
        "Google sem URL original:", unresolved_google,
        "artigos novos:", new_for_country
    )

    items.extend(collected)

# Distribuir os pedidos de forma equilibrada pelos 13 países, em vez de
# consumir toda a quota nos primeiros países da lista.
by_country = {code: [] for code, *_ in COUNTRIES}
for item in items:
    if item.get("article_origin") != "gemini" and enough_facts(item):
        by_country[item["country"]].append(item)
    elif not item.get("article") and not enough_facts(item):
        insufficient += 1

# Priorizar notícias ainda sem texto e depois resumos a melhorar.
for group in by_country.values():
    group.sort(key=lambda x: (bool(x.get("article")), x.get("date", "")))

country_stats = {code: {"pedidos": 0, "artigos": 0} for code, *_ in COUNTRIES}

while API_KEY and requests < MAX_API_REQUESTS and any(by_country.values()):
    for code, *_ in COUNTRIES:
        if requests >= MAX_API_REQUESTS:
            break
        if not by_country[code]:
            continue
        item = by_country[code].pop(0)
        requests += 1
        country_stats[code]["pedidos"] += 1
        generated = generate(item)
        if generated:
            item["article"] = generated
            item["article_origin"] = "gemini"
            articles += 1
            country_stats[code]["artigos"] += 1

# Todas as notícias passam a poder abrir uma janela de leitura interna.
# Quando não houver artigo original, apresentar APENAS o resumo existente,
# com indicação explícita, sem acrescentar factos não verificados.
for item in items:
    if not item.get("article"):
        summary = clean(item.get("summary", ""), 1000)
        title = clean(item.get("title", ""), 300)
        item["article"] = (
            "Informação disponível: " + summary
            if summary else
            "Informação disponível: " + title + ". "
            "Ainda não existe informação suficiente para desenvolver este artigo."
        )
        item["article_origin"] = "resumo"

print("Distribuição dos pedidos Gemini por país:")
for code, name, *_ in COUNTRIES:
    stats = country_stats[code]
    print(f"  {name}: {stats['pedidos']} pedidos; {stats['artigos']} artigos desenvolvidos")

print("Pedidos Gemini nesta execução:", requests)
print("Artigos desenvolvidos pelo Gemini:", articles)
print("Notícias com leitura interna:", sum(bool(x.get("article")) for x in items))

OUT.write_text(
    json.dumps(
        {
            "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "items": items
        },
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

print("Total de notícias:", len(items))
print("TOTAL COM IMAGENS:", sum(bool(x.get("image")) for x in items))
print("TOTAL SEM IMAGENS:", sum(not bool(x.get("image")) for x in items))
print("Sem factos suficientes:", insufficient)
print("Pedidos à API:", requests)
print("Artigos novos:", articles)
