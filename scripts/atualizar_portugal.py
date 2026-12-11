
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

    # Encontrar uma unica secao Portugal e confirmar os seus limites.
    aberturas = list(re.finditer(
        r"<section\b[^>]*\bid\s*=\s*[\"\']portugal[\"\'][^>]*>",
        conteudo, re.IGNORECASE
    ))
    if len(aberturas) != 1:
        raise RuntimeError(
            f"Esperada uma secao Portugal; encontradas {len(aberturas)}. "
            "index.html preservado."
        )

    abertura = aberturas[0]
    # O HTML atual usa secoes irmas (Portugal, Desporto, etc.).
    # Nao editar se houver secoes aninhadas ou limites ambiguos.
    fecho = re.search(r'</section\s*>', conteudo[abertura.end():], re.I)
    if fecho is None:
        raise RuntimeError("Fecho da secao Portugal nao encontrado.")
    fim = abertura.end() + fecho.end()
    interior = conteudo[abertura.end():abertura.end() + fecho.start()]
    if re.search(r'<section\b', interior, re.I):
        raise RuntimeError("Secao aninhada em Portugal; edicao cancelada.")
    if re.search(r"\bid\s*=\s*[\"\']desporto[\"\']", interior, re.I):
        raise RuntimeError("Desporto dentro de Portugal; edicao cancelada.")
    # O bloco seguinte deve ser outra secao ou o fim do conteudo principal.
    depois = conteudo[fim:]
    if not re.match(r'\s*(?:<section\b|</main\s*>)', depois, re.I):
        raise RuntimeError("Estrutura apos Portugal inesperada; edicao cancelada.")

    artigos = criar_artigos(noticias)

    nova_secao = (
        abertura.group(0)
        + '\n<h2 id="h-portugal">Portugal</h2>'
        + '\n<div class="grelha">'
        + artigos
        + '\n</div>\n'
        + '</section>'
    )

    novo_conteudo = (
        conteudo[:abertura.start()]
        + nova_secao
        + conteudo[fim:]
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

        
