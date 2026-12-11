
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# Fontes internacionais
FONTES = [
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("The Guardian", "https://www.theguardian.com/world/rss"),
    ("RTP Notícias", "https://www.rtp.pt/noticias/rss/mundo"),
]

LIMITE = 6
FICHEIRO = Path("index.html")


def obter_noticias(nome, url):
    noticias = []

    try:
        pedido = urllib.request.Request(
            url,
            headers={"User-Agent": "NoticiasWebne/1.0"}
        )

        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            conteudo = resposta.read()

        raiz = ET.fromstring(conteudo)

        for item in raiz.findall(".//item"):
            titulo = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            data = (item.findtext("pubDate") or "").strip()

            if not titulo or not link.startswith(("https://", "http://")):
                continue

            try:
                publicada = parsedate_to_datetime(data)
                if publicada.tzinfo is None:
                    publicada = publicada.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError, IndexError):
                publicada = datetime.now(timezone.utc)

            noticias.append({
                "titulo": html.unescape(titulo),
                "link": link,
                "fonte": nome,
                "data": publicada,
            })

    except Exception as erro:
        print(f"Erro na fonte {nome}: {erro}")

    return noticias


def criar_html(noticias):
    artigos = []

    for numero, noticia in enumerate(noticias):
        destaque = " grande" if numero == 0 else ""

        titulo = html.escape(noticia["titulo"])
        link = html.escape(noticia["link"], quote=True)
        fonte = html.escape(noticia["fonte"])

        data_iso = noticia["data"].strftime("%Y-%m-%d")
        data_texto = noticia["data"].strftime("%d/%m/%Y")

        artigo = f"""
          <article class="noticia{destaque}">
            <div class="texto">
              <div class="data">
                <time datetime="{data_iso}">{data_texto}</time>
                · {fonte}
              </div>
              <h3>
                <a href="{link}" target="_blank"
                   rel="noopener noreferrer">
                  {titulo}
                </a>
              </h3>
              <p>Leia a notícia completa na fonte original.</p>
            </div>
          </article>"""

        artigos.append(artigo)

    return (
        '<section id="mundo" aria-labelledby="h-mundo">\n'
        '        <h2 id="h-mundo">Mundo</h2>\n'
        '        <div class="grelha">\n'
        + "\n".join(artigos)
        + '\n        </div>\n'
        '      </section>'
    )


def atualizar():
    if not FICHEIRO.exists():
        raise FileNotFoundError("index.html não encontrado")

    todas = []

    for nome, url in FONTES:
        novas = obter_noticias(nome, url)
        print(f"{nome}: {len(novas)} notícias")
        todas.extend(novas)

    if not todas:
        print("Nenhuma notícia encontrada. Site preservado.")
        return

    todas.sort(key=lambda n: n["data"], reverse=True)

    selecionadas = []
    titulos = set()

    for noticia in todas:
        chave = noticia["titulo"].casefold()

        if chave in titulos:
            continue

        titulos.add(chave)
        selecionadas.append(noticia)

        if len(selecionadas) >= LIMITE:
            break

    conteudo = FICHEIRO.read_text(encoding="utf-8")

    padrao = (
        r'<section\b(?=[^>]*\bid=["\']mundo["\'])'
        r'[^>]*>.*?</section\s*>'
    )

    novo, quantidade = re.subn(
        padrao,
        lambda _: criar_html(selecionadas),
        conteudo,
        count=1,
        flags=re.DOTALL | re.IGNORECASE
    )

    if quantidade != 1:
        raise RuntimeError("Secção Mundo não encontrada")

    if novo != conteudo:
        FICHEIRO.write_text(novo, encoding="utf-8")
        print("Secção Mundo atualizada com sucesso!")
    else:
        print("Sem alterações nas notícias.")


if __name__ == "__main__":
    atualizar()
          
