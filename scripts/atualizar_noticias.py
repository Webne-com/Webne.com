import json, urllib.request, urllib.parse, xml.etree.ElementTree as ET, html, re, datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
countries=[('mz', 'Moçambique', 'pt-MZ', 'MZ'), ('pt', 'Portugal', 'pt-PT', 'PT'), ('br', 'Brasil', 'pt-BR', 'BR'), ('us', 'Estados Unidos', 'en-US', 'US'), ('in', 'Índia', 'en-IN', 'IN'), ('gb', 'Reino Unido', 'en-GB', 'GB'), ('ca', 'Canadá', 'en-CA', 'CA'), ('de', 'Alemanha', 'de-DE', 'DE'), ('fr', 'França', 'fr-FR', 'FR'), ('au', 'Austrália', 'en-AU', 'AU'), ('jp', 'Japão', 'ja-JP', 'JP'), ('za', 'África do Sul', 'en-ZA', 'ZA'), ('cn', 'China', 'zh-CN', 'CN')]

def clean(x):
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>"," ",x or ""))).strip()[:450]
old={}
out=ROOT/"noticias.json"
if out.exists():
    try:
        for x in json.loads(out.read_text(encoding="utf-8")).get("items",[]):old.setdefault(x.get("country"),[]).append(x)
    except Exception:pass
items=[]
for code,name,lang,region in countries:
    try:
        q=urllib.parse.quote(name)
        url=f"https://news.google.com/rss/search?q={q}&hl={lang}&gl={region}&ceid={region}:{lang.split('-')[0]}"
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req,timeout=20) as response: xml=response.read(1500000)
        feed=ET.fromstring(xml)
        current=[]
        for entry in feed.findall("./channel/item")[:10]:
            val=lambda t:(entry.findtext(t) or "").strip()
            link=val("link")
            if not link.startswith("https://"):continue
            source=entry.find("source")
            current.append({"country":code,"title":clean(val("title")),"summary":clean(val("description")),"url":link,"date":val("pubDate"),"source":source.text if source is not None else "Google Notícias","image":""})
        if not current:current=old.get(code,[])[:10]
        print(name,len(current))
    except Exception as e:
        print(name,"falha:",type(e).__name__)
        current=old.get(code,[])[:10]
    items.extend(current)
out.write_text(json.dumps({"updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"items":items},ensure_ascii=False,indent=2),encoding="utf-8")
