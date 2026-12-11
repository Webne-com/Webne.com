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
LICENCAS_ACEITES = ('cc-by-4.0', 'cc-by-sa-4.0', 'cc-by-3.0', 'cc-by-sa-3.0', 'cc0', 'public domain')


def obter(url):
    pedido = urllib.request.Request(url, headers={
        'User-Agent': 'NoticiasWebne/1.0 (contacto: noticiaswebne.com)',
        'Accept': 'application/json, application/xml, text/xml, */*',
    })
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        return resposta.read()


def limpar(texto):
    return re.sub(r'<[^>]*>', '', html.unescape(texto or '')).strip()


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


def procurar_foto_autorizada(titulo):
    """Usa apenas correspondências de título muito próximas; caso contrário, sem fotografia."""
    # Títulos de notícias costumam ser específicos; procurar no Commons não garante
    # correspondência ao evento. Exigimos vários termos em comum no nome do ficheiro.
    palavras = [p for p in re.findall(r'[\w-]+', titulo.casefold()) if len(p) >= 5]
    if len(palavras) < 3:
        return None
    consulta = ' '.join(palavras[:7])
    parametros = {
        'action': 'query', 'format': 'json', 'generator': 'search',
        'gsrsearch': f'filetype:bitmap {consulta}', 'gsrnamespace': '6',
        'gsrlimit': '8', 'prop': 'imageinfo', 'iiprop': 'url|extmetadata',
        'iiurlwidth': '1000',
    }
    try:
        dados = json.loads(obter(API_COMMONS + '?' + urllib.parse.urlencode(parametros)))
        paginas = dados.get('query', {}).get('pages', {}).values()
        for pagina in paginas:
            nome = limpar(pagina.get('title', '')).casefold()
            coincidencias = sum(p in nome for p in set(palavras))
            if coincidencias < max(3, min(5, len(set(palavras)) // 2)):
                continue
            info = (pagina.get('imageinfo') or [{}])[0]
            metadados = info.get('extmetadata', {})
            licenca = limpar(metadados.get('LicenseShortName', {}).get('value', '')).casefold()
            if not any(x in licenca for x in LICENCAS_ACEITES):
                continue
            imagem = info.get('thumburl') or info.get('url')
            pagina_foto = info.get('descriptionurl')
            autor = limpar(metadados.get('Artist', {}).get('value', ''))
            if imagem and imagem.startswith('https://') and pagina_foto and pagina_foto.startswith('https://'):
                return {'url': imagem, 'pagina': pagina_foto,
                        'autor': autor[:120] or 'Autor indicado no Wikimedia Commons',
                        'licenca': licenca}
    except Exception as erro:
        print(f'Imagem não encontrada: {erro}')
    return None


def escapar(valor):
    return html.escape(str(valor), quote=True)


def criar_secao(noticias):
    partes = ['<section id="mundo" aria-labelledby="h-mundo">',
              '<h2 id="h-mundo">Mundo</h2>', '<div class="grelha">']
    for i, noticia in enumerate(noticias):
        titulo = escapar(noticia['titulo'])
        link = escapar(noticia['link'])
        fonte = escapar(noticia['fonte'])
        data = noticia['data']
        classe = 'noticia grande' if i == 0 else 'noticia'
        foto = noticia.get('foto')
        if foto:
            # Usa <img> em vez de imagem CSS para evitar problemas de aspas/entidades.
            imagem_html = (f'<div class="foto" style="background:none;overflow:hidden;height:170px">'
                           f'<img src="{escapar(foto["url"])}" alt="{titulo}" loading="lazy" '
                           'style="width:100%;height:100%;object-fit:cover">'
                           '</div>'
                           f'<small>Foto: {escapar(foto["autor"])} · '
                           f'<a href="{escapar(foto["pagina"])}" target="_blank" '
                           f'rel="noopener noreferrer">{escapar(foto["licenca"])} / Wikimedia Commons</a></small>')
        else:
            imagem_html = ''  # Sem fotografia, não mostra um bloco azul.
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
        noticia['foto'] = procurar_foto_autorizada(noticia['titulo'])
    original = FICHEIRO.read_text(encoding='utf-8')
    padrao = r'<section\b(?=[^>]*\bid=["\']mundo["\'])[^>]*>.*?</section\s*>'
    novo, n = re.subn(padrao, lambda _: criar_secao(selecionadas), original,
                     count=1, flags=re.I | re.S)
    if n != 1:
        raise RuntimeError('Secção Mundo não encontrada; index.html não foi alterado.')
    if novo != original:
        FICHEIRO.write_text(novo, encoding='utf-8')
        print('Mundo atualizado. Fotos usadas apenas com licença e correspondência verificadas.')
    else:
        print('Sem alterações.')


if __name__ == '__main__':
    atualizar()
            
