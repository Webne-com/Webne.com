
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
import html
import re

SITE = Path("index.html")
RSS = "https://www.rtp.pt/noticias/rss/pais"
LIMITE = 6


class LeitorHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imagens = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "img":
            return

        dados = dict(attrs)
        src = html.unescape(dados.get("src", ""))

        if src.startswith("https://"):
            self.imagens.append(src)


def limpar(texto):
    return re.sub(
        r"\s+", " ",
        html.unescape(texto or "")
    ).strip()


def imagem_da_descricao(descricao):
    leitor = LeitorHTML()
    leitor.feed(descricao or "")

    for imagem in leitor.imagens:
        if "default_rtpnoticias" in imagem.lower():
            continue

        return imagem

    return ""


def obter_noticias():
    noticias = []
    vistos = set()

    pedido = Request(
        RSS,
        headers={
            "User-Agent": "NoticiasWebne/1.0"
        }
    )

    try:
        with urlopen(pedido, timeout=25) as resposta:
            raiz = ET.fromstring(resposta.read())
    except Exception as erro:
        print("Erro ao consultar RTP:", erro)
        return []

    for item in raiz.findall(".//item"):
        titulo = limpar(item.findtext("title"))
        link = limpar(item.findtext("link"))
        descricao_html = (
            item.findtext("description") or ""
        )

        imagem = imagem_da_descricao(
            descricao_html
        )

        if not titulo or not imagem:
            continue

        if urlparse(link).scheme != "https":
            continue

        if link in vistos:
            continue

        vistos.add(link)

        descricao = limpar(
            re.sub(
                r"<[^>]+>",
                " ",
                descricao_html
            )
        )

        noticias.append({
            "titulo": titulo,
            "link": link,
            "descricao": descricao[:200],
            "imagem": imagem
        })

        if len(noticias) >= LIMITE:
            break

    return noticias


def criar_artigos(noticias):
    artigos = []

    for numero, noticia in enumerate(noticias):
        titulo = html.escape(
            noticia["titulo"]
        )

        link = html.escape(
            noticia["link"],
            quote=True
        )

        descricao = html.escape(
            noticia["descricao"]
        )

        imagem = html.escape(
            noticia["imagem"],
            quote=True
        )

        destaque = numero == 0

        classe = (
            "noticia grande"
            if destaque else "noticia"
        )

        etiqueta = (
            '<div class="destaque-etiqueta">'
            'NOTÍCIA EM DESTAQUE</div>'
            if destaque else ""
        )

        carregamento = (
            "eager" if destaque else "lazy"
        )

        artigos.append(f"""
        <article class="{classe}">
          <img
            src="{imagem}"
            alt="{titulo}"
            loading="{carregamento}"
            decoding="async"
            style="
              width:100%;
              aspect-ratio:16/9;
              object-fit:cover;
              display:block;
              border-radius:8px;
            ">
          <div class="texto">
            {etiqueta}
            <div class="data">
              RTP Notícias
            </div>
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

    return "\n".join(artigos)


def atualizar():
    if not SITE.exists():
        raise FileNotFoundError(
            "index.html nao encontrado"
        )

    noticias = obter_noticias()

    if not noticias:
        print(
            "Sem noticias com imagens. "
            "Site preservado."
        )
        return

    conteudo = SITE.read_text(
        encoding="utf-8"
    )

    # Localizar a secao Portugal
    # independentemente da ordem dos atributos.

    padrao = (
        r'(<section\b[^>]*\bid=["\']portugal["\'][^>]*>)'
        r'.*?'
        r'(</section\s*>)'
    )

    resultado = re.search(
        padrao,
        conteudo,
        re.DOTALL | re.IGNORECASE
    )

    if not resultado:
        print(
            "ERRO: Secao Portugal nao encontrada."
        )
        print(
            "Verifique se index.html contem "
            '<section id="portugal">'
        )
        return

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
            f"Portugal atualizado: "
            f"{len(noticias)} noticias com imagens."
        )
    else:
        print("Sem alteracoes.")


if __name__ == "__main__":
    atualizar()
            
