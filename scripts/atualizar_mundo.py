
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

FONTES = [
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("The Guardian", "https://www.theguardian.com/world/rss"),
    ("RTP Notícias", "https://www.rtp.pt/noticias/rss/mundo"),
]

# Acrescenta aqui apenas fontes cujas imagens
# tens autorização para apresentar no teu site.
FONTES_IMAGENS_AUTORIZADAS = set()

FICHEIRO = Path("index.html")
LIMITE = 6


def texto(elemento, nome):
    return (elemento.findtext(nome) or "").strip()


def imagem_valida(url):
    if not url:
        return False
    endereco = urlparse(url)
    return endereco.scheme == "https" and bool(endereco.netloc)


def procurar_imagem(item):
    # Procura imagens nos campos RSS e Media RSS.
    for elemento in item.iter():
        nome = elemento.tag.split("}")[-1].lower()

        if nome in ("thumbnail", "content", "enclosure"):
            url = elemento.attrib.get("url", "")
            tipo = elemento.attrib.get("type", "")

            if imagem_valida(url):
                if nome != "enclosure" or tipo.startswith("image/"):
                    return url

    descricao = texto(item, "description")
    descricao = html.unescape(descricao)

    encontrada = re.search(
        r'<img[^>]+src=["\'](https://[^"\']+)',
        descricao,
        flags=re.IGNORECASE
    )

    if encontrada and imagem_valida(encontrada.group(1)):
        return encontrada.group(1)

    return None


def obter_noticias(fonte, url):
    noticias = []

    try:
        pedido = urllib.request.Request(
            url,
            headers={"User-Agent": "NoticiasWebne/1.0"}
        )

        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            raiz = ET.fromstring(resposta.read())

        for item in raiz.findall(".//item"):
            titulo = texto(item, "title")
            link = texto(item, "link")
            data = texto(item, "pubDate")

            if not titulo or not link.startswith("https://"):
                continue

            try:
                publicada = parsedate_to_datetime(data)
                if publicada.tzinfo is None:
                    publicada = publicada.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError, IndexError):
                publicada = datetime.now(timezone.utc)

            imagem = None

            if fonte in FONTES_IMAGENS_AUTORIZADAS:
                imagem = procurar_imagem(item)

            noticias.append({
                "titulo": html.unescape(titulo),
                "link": link,
                "fonte": fonte,
                "imagem": imagem,
                "data": publicada
            })

    except Exception as erro:
        print(f"Erro em {fonte}: {erro}")

    return noticias


def criar_html(noticias):
    artigos = []

    for numero, noticia in enumerate(noticias):
        classe = "noticia grande" if numero == 0 else "noticia"

        titulo = html.escape(noticia["titulo"])
        link = html.escape(noticia["link"], quote=True)
        fonte = html.escape(noticia["fonte"])
        data = noticia["data"].strftime("%d/%m/%Y")
        data_iso = noticia["data"].strftime("%Y-%m-%d")

        imagem = noticia["imagem"]

        if imagem:
            url_imagem = html.escape(imagem, quote=True)
            foto = (
                f'<div class="foto" role="img" '
                f'aria-label="{titulo}" '
                f'style="--img:url(&quot;{url_imagem}&quot;)">'
                f'</div>'
            )
        else:
            foto = '<div class="foto"></div>'

        artigos.append(f"""
          <article class="{classe}">
            {foto}
            <div class="texto">
              <div class="data">
                <time datetime="{data_iso}">{data}</time>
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
          </article>""")

    return (
        '<section id="mundo" aria-labelledby="h-mundo">\n'
        '<h2 id="h-mundo">Mundo</h2>\n'
        '<div class="grelha">\n'
        + "\n".join(artigos)
        + '\n</div>\n</section>'
    )


def atualizar():
    todas = []

    for fonte, url in FONTES:
        noticias = obter_noticias(fonte, url)
        print(f"{fonte}: {len(noticias)} notícias")
        todas.extend(noticias)

    if not todas:
        print("Nenhuma notícia. Site preservado.")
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

        if len(selecionadas) == LIMITE:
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
        print("Mundo atualizado com sucesso!")
    else:
        print("Nenhuma alteração necessária.")


if __name__ == "__main__":
    atualizar()
    
