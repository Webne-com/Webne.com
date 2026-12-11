
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
import html
import re

SITE = Path("index.html")
FONTES = ["https://www.rtp.pt/noticias/rss/pais"]

def limpar(texto):
    return re.sub(r"\s+", " ", html.unescape(texto or "")).strip()

def obter_noticias():
    noticias = []

    for fonte in FONTES:
        try:
            pedido = Request(
                fonte,
                headers={"User-Agent": "NoticiasWebne/1.0"}
            )
            with urlopen(pedido, timeout=20) as resposta:
                raiz = ET.fromstring(resposta.read())

            for item in raiz.findall(".//item")[:8]:
                titulo = limpar(item.findtext("title"))
                link = limpar(item.findtext("link"))
                descricao = limpar(item.findtext("description"))

                if not titulo or urlparse(link).scheme not in ("http", "https"):
                    continue

                imagem = ""
                media = item.find("enclosure")

                if media is not None:
                    url = media.get("url", "")
                    tipo = media.get("type", "")
                    if tipo.startswith("image/") and urlparse(url).scheme == "https":
                        imagem = url

                descricao = limpar(
                    re.sub(r"<[^>]*>", "", descricao)
                )

                noticias.append({
                    "titulo": titulo,
                    "link": link,
                    "descricao": descricao[:180],
                    "imagem": imagem,
                    "fonte": "RTP"
                })

        except Exception as erro:
            print("Erro ao consultar RSS:", erro)

    return noticias

def criar_artigos(noticias):
    partes = []

    for noticia in noticias[:6]:
        titulo = html.escape(noticia["titulo"])
        link = html.escape(noticia["link"], quote=True)
        descricao = html.escape(noticia["descricao"])
        fonte = html.escape(noticia["fonte"])
        imagem = html.escape(noticia["imagem"], quote=True)

        foto = ""
        if imagem:
            foto = (
                f'<img src="{imagem}" alt="{titulo}" '
                'loading="lazy" style="width:100%;height:auto;">'
            )

        partes.append(f"""
        <article class="noticia">
          {foto}
          <div class="texto">
            <div class="data">{fonte}</div>
            <h3><a href="{link}" target="_blank"
              rel="noopener noreferrer">{titulo}</a></h3>
            <p>{descricao}</p>
          </div>
        </article>
        """)

    return "\n".join(partes)

def atualizar():
    if not SITE.exists():
        raise FileNotFoundError("index.html nao encontrado")

    conteudo = SITE.read_text(encoding="utf-8")
    noticias = obter_noticias()

    if not noticias:
        print("Sem noticias. Site preservado.")
        return

    padrao = (
        r'(<section\s+id="portugal"\b[^>]*>)'
        r'.*?'
        r'(</section>)'
    )

    resultado = re.search(padrao, conteudo, re.DOTALL)

    if not resultado:
        raise RuntimeError("Secao Portugal nao encontrada")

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
        SITE.write_text(novo_conteudo, encoding="utf-8")
        print("Portugal atualizado com sucesso.")
    else:
        print("Sem alteracoes.")

if __name__ == "__main__":
    atualizar()
  
