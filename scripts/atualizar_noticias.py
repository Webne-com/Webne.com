#!/usr/bin/env python3
"""Notícias Webne: RSS por país, artigos originais com factos verificados no RSS.
Não copia notícias integrais; sem dados suficientes, mantém o resumo e a fonte.
"""
import datetime as dt
import unicodedata
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'noticias.json'
API_KEY = os.environ.get('OPENAI_API_KEY', '').strip()
MODEL = os.environ.get('OPENAI_MODEL', 'gpt-4.1-mini')
# Limite prudente: 2 pedidos no total por execução, não 2 por país.
MAX_API_REQUESTS = max(0, min(int(os.environ.get('MAX_ARTICLES_PER_RUN', '2')), 5))
MIN_FACT_CHARS = 180
PER_CATEGORY = 3  # Até três notícias por tema e país.
GENERAL_LIMIT = 10
TOPICS = ['Política','Desporto','Economia','Cultura','Tecnologia','Saúde','Educação','Mundo']
SEARCH_TERMS = {
 'pt': ['política governo eleições','futebol desporto','economia negócios','cultura música cinema','tecnologia inovação','saúde medicina','educação escolas','notícias internacionais mundo'],
 'en': ['politics government elections','football sports','economy business','culture music cinema','technology innovation','health medicine','education schools','international world news'],
 'de': ['Politik Regierung Wahlen','Fußball Sport','Wirtschaft Finanzen','Kultur Musik Kino','Technologie Innovation','Gesundheit Medizin','Bildung Schulen','internationale Nachrichten Welt'],
 'fr': ['politique gouvernement élections','football sport','économie entreprises','culture musique cinéma','technologie innovation','santé médecine','éducation écoles','actualités internationales monde'],
 'ja': ['政治 選挙 政府','スポーツ サッカー','経済 ビジネス','文化 音楽 映画','技術 テクノロジー','健康 医療','教育 学校','国際 世界 ニュース'],
 'zh': ['政治 政府 选举','体育 足球','经济 商业','文化 音乐 电影','科技 技术','健康 医疗','教育 学校','国际 世界 新闻'],
}

COUNTRIES = [
 ('mz','Moçambique','pt-MZ','MZ',[]),
 ('pt','Portugal','pt-PT','PT',[
   ('RTP Notícias','https://www.rtp.pt/noticias/rss/pais'),
   ('RTP Economia','https://www.rtp.pt/noticias/rss/economia'),
   ('RTP Desporto','https://www.rtp.pt/noticias/rss/desporto')]),
 ('br','Brasil','pt-BR','BR',[]),
 ('us','Estados Unidos','en-US','US',[]),
 ('in','Índia','en-IN','IN',[]),
 ('gb','Reino Unido','en-GB','GB',[
   ('BBC UK','https://feeds.bbci.co.uk/news/uk/rss.xml')]),
 ('ca','Canadá','en-CA','CA',[]),
 ('de','Alemanha','de-DE','DE',[]),
 ('fr','França','fr-FR','FR',[]),
 ('au','Austrália','en-AU','AU',[]),
 ('jp','Japão','ja-JP','JP',[]),
 ('za','África do Sul','en-ZA','ZA',[]),
 ('cn','China','zh-CN','CN',[]),
]
MEDIA = '{http://search.yahoo.com/mrss/}'
CONTENT = '{http://purl.org/rss/1.0/modules/content/}'
ATOM = '{http://www.w3.org/2005/Atom}'

def clean(value, limit=2000):
    value = html.unescape(value or '')
    value = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', value, flags=re.I|re.S)
    value = re.sub(r'<[^>]+>', ' ', value)
    return re.sub(r'\s+', ' ', html.unescape(value)).strip()[:limit]

def image_url(url):
    if not isinstance(url,str): return ''
    url = html.unescape(url.strip())
    p = urllib.parse.urlparse(url)
    if p.scheme != 'https' or not p.netloc: return ''
    if re.search(r'\.svg(?:$|[?#])', p.path, re.I): return ''
    return url

def find_image(entry):
    """Usa apenas URLs de imagem fornecidas no próprio RSS/Atom da fonte."""
    candidates=[]
    # Alguns editores publicam a fotografia em media:group, media:content,
    # media:thumbnail, enclosure ou elementos image/thumbnail próprios.
    for node in entry.iter():
        tag=node.tag.rsplit('}',1)[-1].lower()
        if tag in ('content','thumbnail','enclosure','image','imageurl','picture'):
            typ=(node.get('type') or node.get('medium') or '').lower()
            url=node.get('url') or node.get('href') or ''
            if url and (typ in ('','image') or typ.startswith('image/')):
                candidates.append(url)
            if tag in ('imageurl','picture') and node.text:
                candidates.append(node.text.strip())
    for tag in ('description',CONTENT+'encoded','summary',ATOM+'content'):
        raw=html.unescape(entry.findtext(tag) or '')
        candidates.extend(re.findall(r'<img\b[^>]*\b(?:src|data-src)=["\']([^"\']+)',raw,re.I))
    # Não usar avatares, logos ou imagens genéricas para notícias.
    for candidate in candidates:
        url=image_url(candidate)
        if url and not re.search(r'(?:logo|avatar|favicon|placeholder|default_image)',urllib.parse.urlparse(url).path,re.I):
            return url
    return ''

def download(url):
    req=urllib.request.Request(url,headers={'User-Agent':'NoticiasWebne/2.0 (+https://noticiaswebne.com)'})
    with urllib.request.urlopen(req,timeout=15) as res:
        return res.read(1_500_000)

def parse_feed(xml,code,source_name):
    root=ET.fromstring(xml)
    entries=root.findall('./channel/item')
    if not entries: entries=root.findall(ATOM+'entry')
    output=[]
    for entry in entries[:40]:
        def val(*tags):
            for tag in tags:
                txt=entry.findtext(tag)
                if txt: return txt.strip()
            return ''
        link=val('link')
        if not link:
            node=entry.find(ATOM+'link')
            link=node.get('href','') if node is not None else ''
        if not link.startswith('https://'): continue
        title=clean(val('title',ATOM+'title'),300)
        summary=clean(val(CONTENT+'encoded','description','summary',ATOM+'summary',ATOM+'content'))
        # Google News frequentemente repete o título em vez de trazer factos.
        source_node=entry.find('source')
        source=(source_node.text or '').strip() if source_node is not None else source_name
        if not title: continue
        output.append({'country':code,'title':title,'summary':summary[:1000],
            'url':link,'date':val('pubDate',ATOM+'updated',ATOM+'published'),
            'source':source or source_name,'image':find_image(entry)})
    return output

def google_feed(query,lang,region):
    language=lang.split('-')[0]
    return ('Google Notícias','https://news.google.com/rss/search?q='+urllib.parse.quote(query)+
       '&hl='+lang+'&gl='+region+'&ceid='+region+':'+language)

def normalize(value):
    value=unicodedata.normalize('NFKD',value.lower())
    return ''.join(c for c in value if not unicodedata.combining(c))

# Regras conservadoras: palavras completas evitam que «arte» corresponda a «parte»
# e «liga» a «obrigação». Prioriza desporto antes de cultura.
CATEGORY_WORDS = {
 'Desporto': r'\b(futebol|football|soccer|sport|sports|desporto|desportos|treinador|atleta|atletas|campeonato|championship|liga|league|jogador|jogadores|partida|match|torneio|tournament|basketball|cricket|tennis|rugby|sportarten|fußball|fussball|deporte|football|スポーツ|サッカー|体育|足球)\b',
 'Política': r'\b(politica|politics|politique|politik|governo|government|gouvernement|regierung|eleicoes|eleicao|elections|election|presidente|president|parlamento|parliament|congresso|congress|ministro|minister|politician|政治|选举|政府)\b',
 'Economia': r'\b(economia|economy|economic|economics|economique|wirtschaft|negocios|business|empresas|company|companies|mercado|markets|inflacao|inflation|banco|bank|financas|finance|financeiro|precos|prices|poupancas|economia|経済|经济)\b',
 'Tecnologia': r'\b(tecnologia|technology|technologie|technologie|tecnologico|software|internet|digital|inteligencia artificial|artificial intelligence|cybersecurity|ciberseguranca|innovation|inovacao|科技|技术|技術|テクノロジー)\b',
 'Saúde': r'\b(saude|health|sante|gesundheit|hospital|hospitais|medicina|medicine|medical|doenca|disease|vaccine|vacina|medecine|健康|医疗|医療)\b',
 'Educação': r'\b(educacao|education|educacion|bildung|escola|escolas|school|schools|universidade|university|universite|universitat|professores|teachers|students|estudantes|教育|学校)\b',
 'Cultura': r'\b(cultura|culture|kultur|musica|music|musik|cinema|cinema|film|filme|filmes|festival|festivais|artes|artista|artist|literatura|literature|livro|books|teatro|theatre|theater|文化|音乐|音楽|映画)\b',
 'Mundo': r'\b(mundo|world|international|internacional|internationale|welt|global|diplomacia|diplomacy|外交|国际|世界|国際)\b',
}

def classify(item, suggested=None):
    title=normalize(item.get('title',''))
    # Evita etiquetas incorretas vindas de pesquisas temáticas: desporto tem
    # precedência sobre cultura, mesmo quando um feed de cultura o encontrou.
    for name in ('Desporto','Política','Economia','Tecnologia','Saúde','Educação','Cultura','Mundo'):
        if re.search(CATEGORY_WORDS[name],title,re.I): return name
    # A categoria da pesquisa é apenas um indicador quando o título é ambíguo.
    return suggested if suggested in TOPICS else 'Outras'

def enough_facts(item):
    title=re.sub(r'\W+','',item['title'].lower())
    summary=re.sub(r'\W+','',item['summary'].lower())
    return len(item['summary'])>=MIN_FACT_CHARS and summary not in title and title not in summary

def generate(item):
    prompt=(
      'Escreve em português europeu um texto jornalístico ORIGINAL, de 2 a 4 parágrafos, '
      'somente com factos explícitos no título e descrição RSS abaixo. '
      'Não inventes números, datas, citações, contexto ou acontecimentos. '
      'Não copies frases longas do texto de origem. '
      'Se não houver informação suficiente, responde apenas INSUFICIENTE. '
      'Não afirmes que leste a notícia integral.\n\n'
      f"Título: {item['title']}\nDescrição: {item['summary']}\nFonte: {item['source']}"
    )
    body=json.dumps({'model':MODEL,'instructions':'És um editor rigoroso. Nunca inventes factos.',
                     'input':prompt,'max_output_tokens':550}).encode()
    req=urllib.request.Request('https://api.openai.com/v1/responses',data=body,
       headers={'Authorization':'Bearer '+API_KEY,'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=40) as res: data=json.load(res)
        output='\n'.join(c.get('text','') for block in data.get('output',[])
             for c in block.get('content',[]) if c.get('type')=='output_text').strip()
        if output.upper().startswith('INSUFICIENTE') or len(output)<180: return ''
        return output[:5000]
    except urllib.error.HTTPError as exc:
        print('API HTTP:',exc.code,'(sem revelar segredos)')
    except Exception as exc:
        print('API erro:',type(exc).__name__)
    return ''

try:
    old_data=json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
except (OSError,ValueError):
    old_data={}
old_by_country={}
for item in old_data.get('items',[]): old_by_country.setdefault(item.get('country'),[]).append(item)
old_by_url={i.get('url'):i for i in old_data.get('items',[]) if i.get('url')}
print('Chave OPENAI_API_KEY disponível:',bool(API_KEY))
items=[]; requests=0; articles=0; insufficient=0
for code,name,lang,region,feeds in COUNTRIES:
    collected=[]; seen=set(); counts={topic:0 for topic in TOPICS}

    def add_item(item, suggested=None, limit=None):
        url=item.get('url','')
        if not url: return False
        if url in seen:
            existing=next((x for x in collected if x.get('url')==url),None)
            if existing is not None and not existing.get('image') and item.get('image'):
                existing['image']=item['image']
            return False
        item['category']=classify(item,suggested)
        if limit is not None and counts.get(item['category'],0)>=limit: return False
        seen.add(url)
        collected.append(item)
        if item['category'] in counts: counts[item['category']]+=1
        return True

    # Primeiro as fontes editoriais, sem ocupar toda a quota de um único tema.
    for source,url in feeds:
        try:
            for item in parse_feed(download(url),code,source):
                add_item(item,limit=PER_CATEGORY)
        except Exception as exc:
            print(name,source,'RSS indisponível:',type(exc).__name__)

    # Pesquisa por cada uma das oito categorias, em TODOS os 13 países.
    language=lang.split('-')[0]
    for topic,terms in zip(TOPICS,SEARCH_TERMS.get(language,SEARCH_TERMS['en'])):
        if counts[topic]>=PER_CATEGORY: continue
        source,url=google_feed(name+' '+terms,lang,region)
        try:
            for item in parse_feed(download(url),code,source):
                if counts[topic]>=PER_CATEGORY: break
                # Não desloca uma notícia de desporto para cultura, por exemplo.
                if classify(item,topic)!=topic: continue
                add_item(item,topic,PER_CATEGORY)
        except Exception as exc:
            print(name,topic,'RSS indisponível:',type(exc).__name__)

    # Complemento geral, para a página inicial e assuntos não classificados.
    source,url=google_feed(name,lang,region)
    try:
        for item in parse_feed(download(url),code,source):
            if len(collected)>=GENERAL_LIMIT+len(TOPICS)*PER_CATEGORY: break
            add_item(item)
    except Exception as exc:
        print(name,'RSS geral indisponível:',type(exc).__name__)

    # Se a rede falhar, mantém as notícias anteriores, sem duplicados.
    for old in old_by_country.get(code,[]):
        if not collected or (len(collected)<GENERAL_LIMIT and old.get('url') not in seen):
            add_item(dict(old),old.get('category'))

    new_for_country=0
    for item in collected:
        prev=old_by_url.get(item.get('url'),{})
        item['image']=image_url(item.get('image')) or image_url(prev.get('image'))
        item['article']=prev.get('article','')
        if not item['article']:
            if not enough_facts(item):
                insufficient+=1
            elif API_KEY and requests<MAX_API_REQUESTS:
                requests+=1
                item['article']=generate(item)
                if item['article']:
                    articles+=1; new_for_country+=1
    print(name,'notícias:',len(collected),'categorias:',{k:v for k,v in counts.items() if v},'com imagem:',sum(bool(x.get('image')) for x in collected),'artigos novos:',new_for_country)
    items.extend(collected)
OUT.write_text(json.dumps({'updated_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                          'items':items},ensure_ascii=False,indent=2),encoding='utf-8')
print('Total de notícias:',len(items))
print('Sem factos suficientes:',insufficient)
print('Pedidos à API:',requests)
print('Artigos novos:',articles)
