import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

FONTES = [
    ('BBC News', 'https://feeds.bbci.co.uk/news/world/rss.xml'),
    ('The Guardian', 'https://www.theguardian.com/world/rss'),
    ('RTP Notícias', 'https://www.rtp.pt/noticias/rss/mundo'),
]
FICHEIRO = Path('index.html')
LIMITE = 6
API_COMMONS = 'https://commons.wikimedia.org/w/api.php'
LICENCAS_ACEITES = {'cc-by-4.0', 'cc-by-sa-4.0', 'cc-by-3.0',
                    'cc-by-sa-3.0', 'cc0', 'public domain mark', 'pdm'}
EXCLUIR_IMAGENS = ('map', 'electoral', 'election results', 'diagram', 'chart', 'flag', 'logo', 'coat of arms', 'locator', 'blank', 'svg', 'infographic')
STOPWORDS = set('about after again against amid among around before being between could first from have into more over says since their there these those through under where which while world years today latest news live with this that were what when will would your para pelas pelos sobre entre desde ainda estão foram mundo notícia notícias'.split())


def obter(url):
    pedido = urllib.request.Request(url, headers={
        'User-Agent': 'NoticiasWebne/1.1 (https://noticiaswebne.com/)',
        'Accept': 'application/json, application/xml, text/xml, */*',
    })
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        return resposta.read()


def limpar(valor):
    if isinstance(valor, dict):
        valor = valor.get('value', '')
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', html.unescape(str(valor or '')))).strip()


def noticias_rss(nome, url):
    resultado = []
    try:
        raiz = ET.fromstring(obter(url))
        for item in raiz.findall('.//item'):
            titulo = limpar(item.findtext('title'))
            link = (item.findtext('link') or '').strip()
            if not titulo or not link.startswith('https://'):
                continue
            try:
                data = parsedate_to_datetime(item.findtext('pubDate') or '')
                if data.tzinfo is None:
                    data = data.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError, IndexError):
                data = datetime.now(timezone.utc)
            resultado.append(dict(titulo=titulo, link=link, fonte=nome, data=data))
    except Exception as erro:
        print(f'Não foi possível consultar {nome}: {erro}')
    return resultado


def termos(texto):
    return [p for p in re.findall(r'[^\W\d_]{4,}', texto.casefold())
            if p not in STOPWORDS]


def traduzir_titulo(titulo, fonte):
    """Traduz títulos ingleses; mantém o original se o serviço falhar.

    MyMemory é um serviço externo, sujeito a limites e às suas condições.
    """
    if fonte == 'RTP Notícias':
        return titulo
    try:
        parametros = urllib.parse.urlencode({
            'q': titulo[:450], 'langpair': 'en|pt-PT'
        })
        resposta = json.loads(obter('https://api.mymemory.translated.net/get?' + parametros))
        traducao = limpar((resposta.get('responseData') or {}).get('translatedText'))
        if (resposta.get('responseStatus') == 200 and traducao
                and 'MYMEMORY WARNING' not in traducao.upper()
                and len(traducao) >= 8):
            return traducao
    except Exception as erro:
        print(f'Tradução indisponível: {erro}')
    return titulo


# Fotografias aprovadas editorialmente, associadas ao URL exato da notícia.
# Sem aprovação, a notícia aparece apenas com texto: evita fotos de pessoas erradas.
# Para acrescentar uma fotografia, verificar manualmente no Wikimedia Commons
# o assunto, autor, licença, página e URL da imagem antes de preencher.
FOTOS_APROVADAS = {
    # 'https://endereco-exato-da-noticia': {
    #     'url': 'https://upload.wikimedia.org/.../fotografia.jpg',
    #     'pagina': 'https://commons.wikimedia.org/wiki/File:...',
    #     'autor': 'Nome do autor',
    #     'licenca': 'cc-by-sa-4.0',
    #     'licenca_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
    #     'assunto': 'Descrição fiel da fotografia',
    # },
}


def procurar_foto_autorizada(noticia):
    """Só usa fotografias verificadas para o URL exato da notícia."""
    foto = FOTOS_APROVADAS.get(noticia['link'])
    if not foto:
        return None
    campos = ('url', 'pagina', 'autor', 'licenca', 'licenca_url', 'assunto')
    if not all(foto.get(campo) for campo in campos):
        return None
    if foto['licenca'].casefold() not in LICENCAS_ACEITES:
        return None
    if not (foto['url'].startswith('https://upload.wikimedia.org/')
            and foto['pagina'].startswith('https://commons.wikimedia.org/wiki/File:')):
        return None
    return foto


def escapar(valor):
    return html.escape(str(valor), quote=True)


def criar_secao(noticias):
    partes = ['<section id="mundo" aria-labelledby="h-mundo">',
              '<h2 id="h-mundo">Mundo</h2>', '<div class="grelha">']
    for i, noticia in enumerate(noticias):
        titulo = escapar(noticia.get('titulo_pt') or noticia['titulo'])
        link = escapar(noticia['link'])
        fonte = escapar(noticia['fonte'])
        data = noticia['data']
        classe = 'noticia grande' if i == 0 else 'noticia'
        foto = noticia.get('foto')
        imagem_html = ''
        if foto:
            imagem_html = (
                '<figure style="margin:0">'
                '<div class="foto" style="background:none;overflow:hidden;height:170px">'
                f'<img src="{escapar(foto["url"])}" alt="Imagem ilustrativa: {escapar(foto["assunto"])}" '
                'loading="lazy" style="width:100%;height:100%;object-fit:cover">'
                '</div>'
                '<figcaption style="font-size:11px;padding:5px 10px;line-height:1.4">'
                'Imagem ilustrativa (não necessariamente do acontecimento). '
                f'Foto: {escapar(foto["autor"])} · '
                f'<a href="{escapar(foto["pagina"])}" target="_blank" rel="noopener noreferrer">'
                f'{escapar(foto["licenca"])} / Wikimedia Commons</a>'
                '</figcaption></figure>'
            )
        partes.append(f'''<article class="{classe}">
{imagem_html}
<div class="texto"><div class="data"><time datetime="{data:%Y-%m-%d}">{data:%d/%m/%Y}</time> · {fonte}</div>
<h3><a href="{link}" target="_blank" rel="noopener noreferrer">{titulo}</a></h3>
<p>Leia a notícia completa na fonte original.</p></div></article>''')
    partes.extend(['</div>', '</section>'])
    return '\n'.join(partes)


def atualizar():
    todas = []
    for nome, url in FONTES:
        novas = noticias_rss(nome, url)
        print(f'{nome}: {len(novas)} notícias')
        todas.extend(novas)
    if not todas:
        print('Sem notícias novas: site preservado.')
        return
    todas.sort(key=lambda n: n['data'], reverse=True)
    selecionadas, vistos = [], set()
    for noticia in todas:
        chave = noticia['titulo'].casefold()
        if chave not in vistos:
            selecionadas.append(noticia)
            vistos.add(chave)
        if len(selecionadas) == LIMITE:
            break
    for noticia in selecionadas:
        noticia['titulo_pt'] = traduzir_titulo(noticia['titulo'], noticia['fonte'])
        print(f'Título em português: {noticia["titulo_pt"][:65]}')
        noticia['foto'] = procurar_foto_autorizada(noticia)
        print(f'Fotografia para {noticia["titulo"][:55]}: ' +
              ('aprovada' if noticia['foto'] else 'sem foto aprovada'))
    original = FICHEIRO.read_text(encoding='utf-8')
    padrao = r'<section\b(?=[^>]*\bid=["\']mundo["\'])[^>]*>.*?</section\s*>'
    novo, n = re.subn(padrao, lambda _: criar_secao(selecionadas), original,
                     count=1, flags=re.I | re.S)
    if n != 1:
        raise RuntimeError('Secção Mundo não encontrada; index.html não foi alterado.')
    if novo != original:
        FICHEIRO.write_text(novo, encoding='utf-8')
        print('Mundo atualizado. Fotografias apenas quando aprovadas editorialmente.')
    else:
        print('Sem alterações.')


if __name__ == '__main__':
    atualizar()
            
