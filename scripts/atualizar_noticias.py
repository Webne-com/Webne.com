#!/usr/bin/env python3
"""Notícias Webne: RSS por país, artigos originais com factos verificados no RSS.
Não copia notícias integrais; sem dados suficientes, mantém o resumo e a fonte.
"""
import datetime as dt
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
    candidates=[]
    for tag in (MEDIA+'content', MEDIA+'thumbnail', 'enclosure'):
        for node in entry.findall(tag):
            typ=node.get('type','')
            if not typ or typ.startswith('image/'):
                candidates.append(node.get('url',''))
    for tag in ('description',CONTENT+'encoded','summary',ATOM+'content'):
        raw=html.unescape(entry.findtext(tag) or '')
        candidates += re.findall(r'<img\b[^>]*\bsrc=[\"\']([^\"\']+)',raw,re.I)
    return next((u for c in candidates if (u:=image_url(c))), '')

def download(url):
    req=urllib.request.Request(url,headers={'User-Agent':'NoticiasWebne/2.0 (+https://noticiaswebne.com)'})
    with urllib.request.urlopen(req,timeout=15) as res:
        return res.read(1_500_000)

def parse_feed(xml,code,source_name):
    root=ET.fromstring(xml)
    entries=root.findall('./channel/item')
    if not entries: entries=root.findall(ATOM+'entry')
    output=[]
    for entry in entries[:25]:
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

def google_feed(name,lang,region):
    language=lang.split('-')[0]
    return ('Google Notícias','https://news.google.com/rss/search?q='+urllib.parse.quote(name)+
       '&hl='+lang+'&gl='+region+'&ceid='+region+':'+language)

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
    collected=[]; seen=set()
    # Prioriza feeds editoriais diretos; usa Google Notícias para completar os 10.
    for source,url in feeds+[google_feed(name,lang,region)]:
        if len(collected)>=10: break
        try:
            entries=parse_feed(download(url),code,source)
            for item in entries:
                if item['url'] in seen: continue
                seen.add(item['url']); collected.append(item)
                if len(collected)>=10: break
        except Exception as exc:
            print(name,source,'RSS indisponível:',type(exc).__name__)
    if not collected: collected=old_by_country.get(code,[])[:10]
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
    print(name,'notícias:',len(collected),'artigos novos:',new_for_country)
    items.extend(collected)
OUT.write_text(json.dumps({'updated_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                          'items':items},ensure_ascii=False,indent=2),encoding='utf-8')
print('Total de notícias:',len(items))
print('Sem factos suficientes:',insufficient)
print('Pedidos à API:',requests)
print('Artigos novos:',articles)
