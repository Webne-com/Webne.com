#!/usr/bin/env python3
"""Traduz notícias de todos os países para pt, en e fr, com cache."""
import json
import os
import time
import urllib.request
import urllib.error
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "noticias.json"
DEST = ROOT / "traducoes.json"
KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
LIMIT = max(0, min(int(os.getenv("MAX_TRANSLATIONS_PER_RUN", "20")), 100))
LANGUAGES = {"pt": "português", "en": "inglês", "fr": "francês"}


def translate(item, lang):
    fields = {k: str(item.get(k) or "") for k in ("title", "summary", "article")}
    prompt = (
        "Traduz fielmente os valores deste JSON para " + LANGUAGES[lang] +
        ". Mantém nomes, datas, números e factos, sem acrescentar informação. "
        "Responde apenas JSON válido com as chaves title, summary, article. "
        "Se article estiver vazio, mantém vazio. Entrada:\n" +
        json.dumps(fields, ensure_ascii=False)
    )
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1,
            "maxOutputTokens": 4096
        }
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent",
        data=payload,
        method="POST",
        headers={"x-goog-api-key": KEY, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
    raw = "".join(
        part.get("text", "")
        for candidate in result.get("candidates", [])
        for part in candidate.get("content", {}).get("parts", [])
    )
    output = json.loads(raw)
    if not isinstance(output, dict) or not all(isinstance(output.get(k), str) for k in fields):
        raise ValueError("Tradução inválida")
    if not output["title"].strip():
        raise ValueError("Título vazio")
    return {k: output[k] for k in fields}


def main():
    if not SOURCE.exists():
        raise SystemExit("Falta noticias.json")
    if not KEY:
        raise SystemExit("Configura GEMINI_API_KEY nos GitHub Actions Secrets")
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    items = data.get("items", [])
    try:
        cache = json.loads(DEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if not isinstance(cache, dict):
        cache = {}
    valid = {item.get("url") for item in items if isinstance(item, dict)}
    cache = {url: value for url, value in cache.items() if url in valid and isinstance(value, dict)}

    groups = defaultdict(deque)
    for item in items:
        if isinstance(item, dict) and item.get("url"):
            groups[str(item.get("country") or "outros").lower()].append(item)
    countries = deque(sorted(groups))
    count = 0
    failures = 0
    while countries and count < LIMIT:
        country = countries.popleft()
        queue = groups[country]
        while queue:
            item = queue.popleft()
            url = item["url"]
            cache.setdefault(url, {})
            missing = [lang for lang in LANGUAGES if lang not in cache[url]]
            if not missing:
                continue
            lang = min(missing, key=lambda code: sum(code in entry for entry in cache.values()))
            try:
                cache[url][lang] = translate(item, lang)
                count += 1
                print("Traduzido", count, "país", country, "idioma", lang, url[:65])
                DEST.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
                time.sleep(1)
            except urllib.error.HTTPError as exc:
                raise SystemExit("Gemini devolveu HTTP " + str(exc.code)) from exc
            except (ValueError, urllib.error.URLError, TimeoutError) as exc:
                failures += 1
                print("Tradução falhou:", country, lang, type(exc).__name__)
                if failures >= 5:
                    raise SystemExit("Cinco falhas de tradução; execução interrompida.")
            queue.append(item)
            break
        if queue:
            countries.append(country)

    DEST.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Traduções novas:", count)
    print("Países com notícias:", ", ".join(sorted(groups)))


if __name__ == "__main__":
    main()
    
