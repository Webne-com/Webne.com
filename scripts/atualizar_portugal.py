
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
import html
import re

SITE = Path("index.html")
FONTES = ["https://www.rtp.pt/noticias/rss/pais"]

NS = {
    "media": "http://search.yahoo.com/mrss/"
}

def limpar(texto):
    return re.sub(
        r"\s+", " ", html.unescape(texto or "")
    ).strip()

def url_seguro(url):
    return urlparse(url).scheme == "https"

def obter_imagem(item):
    candidatos = []

    for elemento in item.findall("enclosure"):
        url = elemento.get("url", "")
        tipo = elemento.get("type", "")
        if tipo.startswith("image/") and url_seguro(url):
            candidatos.append((
                int(elemento.get("width", 0)),
                url
            ))

    for elemento in item.findall(
        "media:content", NS
    ) + item.findall("media:thumbnail", NS):
        url = elemento.get("url", "")
        tipo = elemento.get("type", "")
        if url_seguro(url) and (
            not tipo or tipo.startswith("image/")
        ):
            largura = int(elemento.get("width", 0))
            candidatos.append((largura, url))

    if not candidatos:
        return ""

    candidatos.sort(reverse=True)
    return candidatos[0][1]

def obter_noticias():
    noticias = []
    vistos = set()

    for fonte in FONTES:
        try:
            pedido = Request(
                fonte,
                headers={
                    "User-Agent": "NoticiasWebne/1.0"
                }
            )

            with urlopen(pedido, timeout=20) as resposta:
                raiz = ET.fromstring(resposta.read())

            for item in raiz.findall(".//item"):
                titulo = limpar(item.findtext("title"))
                link = limpar(item.findtext("link"))
                descricao = limpar(
                    re.sub(
                        r"<[^>]*>", "",
                        item.findtext("description") or ""
                    )
                )

                imagem = obter_imagem(item)

                if not titulo or not url_seguro(link):
                    continue

                if not imagem or link in vistos:
                    continue

                vistos.add(link)

                noticias.append({
                    "titulo": titulo,
                    "link": link,
                    "descricao": descricao[:180],
                    "imagem": imagem,
                    "fonte": "RTP"
                })

                if len(noticias) >= 6:
                    break

        except Exception as erro:
            print("Erro ao consultar RSS:", erro)

    return noticias

def criar_artigos(noticias):
    partes = []

    for noticia in noticias:
        titulo = html.escape(noticia["titulo"])
        link = html.escape(
            noticia["link"], quote=True
        )
        descricao = html.escape(
            noticia["descricao"]
        )
        imagem = html.escape(
            noticia["imagem"], quote=True
        )
        fonte = html.escape(noticia["fonte"])

        partes.append(f"""
        <article class="noticia">
          <div class="foto">
            <img
              src="{imagem}"
              alt="{titulo}"
              loading="lazy"
              decoding="async"
              style="width:100%;
                     aspect-ratio:16/9;
                     object-fit:cover;
                     display:block;
                     border-radius:8px;">
          </div>
          <div class="texto">
            <div class="data">{fonte}</div>
            <h3>
              <a href="{link}"
                 target="_blank"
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
        print(
            "Sem noticias com imagens. "
            "Site preservado."
        )
        return

    padrao = (
        r'(<section\s+id="portugal"\b[^>]*>)'
        r'.*?'
        r'(</section>)'
    )

    resultado = re.search(
        padrao, conteudo, re.DOTALL
    )

    if not resultado:
        raise RuntimeError(
            "Secao Portugal nao encontrada"
        )

    artigos = criar_artigos(noticias)

    nova_secao = (
        resultado.group(1)
        + '\n<h2 id="h-portugal">Portugal</h2>'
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
            novo_conteudo,
            encoding="utf-8"
        )
        print(
            "Portugal atualizado com imagens."
        )
    else:
        print("Sem alteracoes.")

if __name__ == "__main__":
    atualizar()
                    
