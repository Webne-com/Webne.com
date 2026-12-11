
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
import html
import re

SITE = Path("index.html")

# Confirmar as condições de reutilização da fonte.
FONTES = [
    "https://www.record.pt/rss"
]

def limpar(texto):
    return re.sub(
        r"\s+", " ",
        html.unescape(texto or "")
    ).strip()

def url_valida(url):
    return urlparse(url).scheme in ("http", "https")

def obter_imagem(item):
    imagem = ""

    # Imagem incluída no RSS
    media = item.find("enclosure")

    if media is not None:
        tipo = media.get("type", "")
        url = media.get("url", "")

        if tipo.startswith("image/") or re.search(
            r"\.(jpg|jpeg|png|webp)(\?|$)",
            url, re.I
        ):
            imagem = url

    # Imagem Media RSS
    if not imagem:
        ns = "{http://search.yahoo.com/mrss/}"
        for nome in ("content", "thumbnail"):
            elemento = item.find(ns + nome)
            if elemento is not None:
                imagem = elemento.get("url", "")
                if imagem:
                    break

    # Imagem na descrição
    if not imagem:
        descricao = item.findtext("description") or ""
        encontrado = re.search(
            r'<img[^>]+src=["\']([^"\']+)',
            descricao, re.I
        )
        if encontrado:
            imagem = html.unescape(encontrado.group(1))

    return imagem if url_valida(imagem) else ""

def obter_noticias():
    noticias = []

    for fonte in FONTES:
        try:
            pedido = Request(
                fonte,
                headers={
                    "User-Agent": "NoticiasWebne/1.0"
                }
            )

            with urlopen(pedido, timeout=20) as resposta:
                dados = resposta.read()

            raiz = ET.fromstring(dados)

            for item in raiz.findall(".//item")[:8]:
                titulo = limpar(item.findtext("title"))
                link = limpar(item.findtext("link"))
                descricao = item.findtext("description") or ""

                if not titulo or not url_valida(link):
                    continue

                descricao = limpar(
                    re.sub(r"<[^>]*>", "", descricao)
                )

                imagem = obter_imagem(item)

                noticias.append({
                    "titulo": titulo,
                    "link": link,
                    "descricao": descricao[:180],
                    "imagem": imagem,
                    "fonte": "Record"
                })

        except Exception as erro:
            print("Erro ao consultar RSS:", erro)

    return noticias

def criar_artigos(noticias):
    partes = []

    for noticia in noticias[:6]:
        titulo = html.escape(noticia["titulo"])
        link = html.escape(
            noticia["link"], quote=True
        )
        descricao = html.escape(noticia["descricao"])
        fonte = html.escape(noticia["fonte"])

        imagem_html = ""

        if noticia["imagem"]:
            imagem = html.escape(
                noticia["imagem"], quote=True
            )
            imagem_html = f"""
            <a href="{link}" target="_blank"
               rel="noopener noreferrer">
              <img src="{imagem}"
                   alt="{titulo}"
                   loading="lazy"
                   style="width:100%;height:190px;
                   object-fit:cover;border-radius:8px;">
            </a>
            """

        partes.append(f"""
        <article class="noticia">
          {imagem_html}
          <div class="texto">
            <div class="data">{fonte}</div>
            <h3>
              <a href="{link}" target="_blank"
                 rel="noopener noreferrer">
                {titulo}
              </a>
            </h3>
            <p>{descricao}</p>
          </div>
        </article>
        """)

    return "\n".join(partes)

def atualizar():
    if not SITE.exists():
        raise FileNotFoundError(
            "index.html nao encontrado"
        )

    conteudo = SITE.read_text(encoding="utf-8")
    noticias = obter_noticias()

    if not noticias:
        print("Sem noticias. Site preservado.")
        return

    padrao = (
        r'(<section\b(?=[^>]*\bid=["\']desporto["\'])'
        r'[^>]*>)'
        r'.*?'
        r'(</section\s*>)'
    )

    resultado = re.search(
        padrao, conteudo, re.DOTALL | re.I
    )

    if not resultado:
        raise RuntimeError(
            "Secao Desporto nao encontrada"
        )

    artigos = criar_artigos(noticias)

    nova_secao = (
        resultado.group(1)
        + '\n<h2 id="h-desporto">Desporto</h2>'
        + '\n<div class="grelha">'
        + artigos
        + '\n</div>\n'
        + resultado.group(2)
    )

    novo_conteudo = (
        conteudo[:resultado.start()]
        + nova_secao
        + conteudo[resultado.end():]
    )

    if novo_conteudo != conteudo:
        SITE.write_text(
            novo_conteudo, encoding="utf-8"
        )
        print("Desporto atualizado com sucesso.")
    else:
        print("Sem alteracoes.")

if __name__ == "__main__":
    atualizar()
            
