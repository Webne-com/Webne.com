#!/usr/bin/env python3
"""Traduz noticias com Gemini, distribuindo pedidos pelos paises."""
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "noticias.json"
DEST = ROOT / "traducoes.json"
KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
LIMIT = max(0, min(int(os.getenv("MAX_TRANSLATIONS_PER_RUN", "20")), 100))
LANGUAGES = {
    "pt": "portugues", "en": "ingles", "zh": "chines simplificado",
    "fr": "frances", "de": "alemao", "ja": "japones",
}
COUNTRIES = ("mz", "pt", "br", "us", "in", "gb", "ca", "de", "fr", "au", "jp", "za", "cn")


def translate(item, lang):
    fields = {k: str(item.get(k) or "") for k in ("title", "summary", "article")}
    prompt = (
        "Traduz fielmente os valores deste JSON para " + LANGUAGES[lang] +
        ". Mantem nomes, datas, numeros e factos, sem acrescentar informacao. "
        "Responde apenas JSON valido com as chaves title, summary, article. "
        "Se article estiver vazio, mantem vazio. Entrada:\n" +
        json.dumps(fields, ensure_ascii=False)
    )
    data = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1,
            "maxOutputTokens": 4096,
        },
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent",
        data=data, method="POST",
        headers={"x-goog-api-key": KEY, "Content-Type": "application/json"},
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
        raise ValueError("Traducao invalida")
    if not output["title"].strip():
        raise ValueError("Titulo vazio")
    return {k: output[k] for k in fields}


def save(cache):
    DEST.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    if not SOURCE.exists():
        raise SystemExit("Falta noticias.json")
    if not KEY:
        raise SystemExit("Configura GEMINI_API_KEY nos GitHub Actions Secrets")

    items = json.loads(SOURCE.read_text(encoding="utf-8")).get("items", [])
    if not isinstance(items, list):
        raise SystemExit("noticias.json: items deve ser uma lista")
    try:
        cache = json.loads(DEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if not isinstance(cache, dict):
        cache = {}

    valid = {x.get("url") for x in items if isinstance(x, dict) and x.get("url")}
    cache = {k: v for k, v in cache.items() if k in valid and isinstance(v, dict)}

    by_country = defaultdict(list)
    for item in items:
        if not isinstance(item, dict) or not item.get("url"):
            continue
        country = str(item.get("country") or "").strip().lower()
        if country not in COUNTRIES:
            continue
        by_country[country].append(item)

    # Prioriza as noticias mais recentes, se tiverem data em formato ISO;
    # se nao, preserva a ordem que ja vem de noticias.json.
    for country in by_country:
        by_country[country].sort(key=lambda x: str(x.get("date") or ""), reverse=True)

    # Distribui cada pedido pelo pais que tem menos traducoes no cache.
    # Nao preenche seis idiomas de um so pais antes de passar aos outros.
    counts = {}
    for country, country_items in by_country.items():
        counts[country] = sum(
            1 for item in country_items
            for lang in LANGUAGES
            if isinstance(cache.get(item["url"], {}).get(lang), dict)
            and cache[item["url"]][lang].get("title")
        )

    count = 0
    failures = 0
    while count < LIMIT:
        candidates = []
        for country in COUNTRIES:
            country_items = by_country.get(country, [])
            # Dentro de cada pais, completa primeiro a noticia mais recente
            # que ainda precisa de algum dos seis idiomas.
            for item in country_items:
                existing = cache.get(item["url"], {})
                missing = [lang for lang in LANGUAGES
                           if not (isinstance(existing.get(lang), dict)
                                   and existing[lang].get("title"))]
                if missing:
                    candidates.append((counts[country], COUNTRIES.index(country), country, item, missing[0]))
                    break
        if not candidates:
            break

        _, _, country, item, lang = min(candidates)
        url = item["url"]
        try:
            translated = translate(item, lang)
            cache.setdefault(url, {})[lang] = translated
            count += 1
            counts[country] += 1
            print("Traduzido", count, "pais", country, "idioma", lang, url[:65], flush=True)
            save(cache)
            time.sleep(1)
        except (ValueError, urllib.error.URLError, TimeoutError) as exc:
            print("Traducao falhou:", country, lang, str(exc)[:180], flush=True)
            if isinstance(exc, urllib.error.HTTPError):
                raise SystemExit("Gemini devolveu HTTP " + str(exc.code) + ". Verifica modelo, quota ou API.")
            # Nao repetir indefinidamente a mesma traducao numa execucao.
            failures += 1
            if failures >= 1:
                raise SystemExit("Erro na resposta Gemini. Tenta novamente mais tarde.")

    save(cache)
    print("Traducoes novas:", count, flush=True)
    print("Paises com noticias:", ", ".join(c for c in COUNTRIES if by_country.get(c)), flush=True)


if __name__ == "__main__":
    main()
            
