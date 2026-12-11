from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
import html
import re

SITE = Path('index.html')
RSS = 'https://www.record.pt/rss'
LIMITE = 6

class ImagensHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'img':
            url = dict(attrs).get('src', '')
            if url.startswith('https://'):
                self.urls.append(url)

def limpar(texto):
    texto = html.unescape(texto or '')
    texto = re.sub(r'<!\[CDATA\[|\]\]>', '', texto, flags=re.I)
    return re.sub(r'\s+', ' ', texto).strip()

def link_seguro(url):
    return urlparse(url).scheme == 'https'

def obter_imagem(item):
    imagens = []
    for enclosure in item.findall('enclosure'):
        url = enclosure.get('url', '')
        tipo = enclosure.get('type', '')
        if tipo.startswith('image/') and link_seguro(url):
            imagens.append(url)
    for nome in ('content', 'thumbnail'):
        for elemento in item.findall('{http://search.yahoo.com/mrss/}' + nome):
            url = elemento.get('url', '')
            if link_seguro(url):
                imagens.append(url)
    leitor = ImagensHTML()
    leitor.feed(item.findtext('description') or '')
    imagens.extend(leitor.urls)
    return next((url for url in imagens if 'default_' not in url.lower()), '')

def obter_noticias():
    try:
        pedido = Request(RSS, headers={'User-Agent': 'NoticiasWebne/1.0'})
        with urlopen(pedido, timeout=25) as resposta:
            raiz = ET.fromstring(resposta.read())
    except Exception as erro:
        print('Não foi possível consultar o RSS:', erro)
        return []

    noticias, vistos = [], set()
    for item in raiz.findall('.//item'):
        titulo = limpar(item.findtext('title'))
        link = limpar(item.findtext('link'))
        if not titulo or not link_seguro(link) or link in vistos:
            continue
        # Apenas artigos da publicação desportiva Record.
        dominio = (urlparse(link).hostname or '').lower()
        if dominio not in ('record.pt', 'www.record.pt'):
            continue
        vistos.add(link)
        descricao_html = item.findtext('description') or ''
        descricao = limpar(re.sub(r'<[^>]+>', ' ', descricao_html))
        noticias.append({
            'titulo': titulo,
            'link': link,
            'descricao': descricao[:180],
            'imagem': obter_imagem(item)
        })
        if len(noticias) >= LIMITE:
            break
    return noticias

def criar_artigos(noticias):
    partes = []
    for numero, noticia in enumerate(noticias):
        titulo = html.escape(noticia['titulo'])
        link = html.escape(noticia['link'], quote=True)
        descricao = html.escape(noticia['descricao'])
        imagem = noticia['imagem']
        classe = 'noticia grande' if numero == 0 else 'noticia'
        imagem_html = ''
        if imagem:
            src = html.escape(imagem, quote=True)
            imagem_html = (f'<a href="{link}" target="_blank" rel="noopener noreferrer">'
                           f'<img src="{src}" alt="{titulo}" loading="lazy" '
                           'style="width:100%;aspect-ratio:16/9;object-fit:cover;'
                           'display:block;border-radius:8px;"></a>')
        etiqueta = '<div class="destaque-etiqueta">NOTÍCIA EM DESTAQUE</div>' if numero == 0 else ''
        partes.append(f'''<article class="{classe}">
          {imagem_html}
          <div class="texto">
            {etiqueta}
            <div class="data">Record</div>
            <h3><a href="{link}" target="_blank" rel="noopener noreferrer">{titulo}</a></h3>
            <p>{descricao}</p>
          </div>
        </article>''')
    return '\n'.join(partes)

def atualizar():
    if not SITE.exists():
        raise FileNotFoundError('index.html não encontrado')
    conteudo = SITE.read_text(encoding='utf-8')
    padrao = re.compile(
        r'(<section\b(?=[^>]*\bid\s*=\s*["\']desporto["\'])[^>]*>)'
        r'(.*?)'
        r'(</section\s*>)',
        re.I | re.S
    )
    resultado = padrao.search(conteudo)
    if not resultado:
        raise RuntimeError('Secção Desporto não encontrada; site preservado')
    noticias = obter_noticias()
    if not noticias:
        print('Sem notícias válidas. Site preservado.')
        return
    nova_secao = (resultado.group(1) + '\n<h2 id="h-desporto">Desporto</h2>\n'
                  '<div class="grelha">\n' + criar_artigos(noticias)
                  + '\n</div>\n' + resultado.group(3))
    novo = conteudo[:resultado.start()] + nova_secao + conteudo[resultado.end():]
    if novo != conteudo:
        SITE.write_text(novo, encoding='utf-8')
        print(f'Desporto atualizado: {len(noticias)} notícias.')
    else:
        print('Sem alterações.')

if __name__ == '__main__':
    atualizar()
        
