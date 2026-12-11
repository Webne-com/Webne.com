
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
import html
import re

SITE = Path("index.html")

# Fonte RSS desportiva.
# Confirmar que a fonte permite este uso.
FONTES = [
    "https://www.record.pt/rss"
]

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
                dados = resposta.read()

            raiz = ET.fromstring(dados)

            for item in raiz.findall(".//item")[:8]:
                titulo = limpar(item.findtext("title"))
                link = limpar(item.findtext("link"))
                descricao = limpar(item.findtext("description"))

                if not titulo or not link:
                    continue

                if urlparse(link).scheme not in ("http", "https"):
                    continue

                descricao = limpar(re.sub(r"<[^>]*>", "", descricao))

                noticias.append({
                    "titulo": titulo,
                    "link": link,
                    "descricao": descricao[:180],
                    "fonte": "Record"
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

        partes.append(f"""
        <article class="noticia">
          <div class="texto">
            <div class="data">{fonte}</div>
            <h3><a href="{link}"
              target="_blank"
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
        print("Sem noticias novas. Site preservado.")
        return

    padrao = (
        r'(<section\s+id="desporto"\b[^>]*>)'
        r'.*?'
        r'(</section>)'
    )

    resultado = re.search(padrao, conteudo, re.DOTALL)

    if not resultado:
        raise RuntimeError("Secao Desporto nao encontrada")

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
        SITE.write_text(novo_conteudo, encoding="utf-8")
        print("Desporto atualizado com sucesso.")
    else:
        print("Sem alteracoes.")

if __name__ == "__main__":
    atualizar()
              
