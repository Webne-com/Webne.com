#!/usr/bin/env python3
"""Traduz notícias existentes usando Gemini; preserva originais e cache."""
import json,os,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"noticias.json"
DEST=ROOT/"traducoes.json"
KEY=os.getenv("GEMINI_API_KEY","").strip()
MODEL=os.getenv("GEMINI_MODEL","gemini-2.5-flash-lite")
LIMIT=max(0,min(int(os.getenv("MAX_TRANSLATIONS_PER_RUN","20")),100))
LANGUAGES={"pt":"português","en":"inglês","zh":"chinês simplificado","fr":"francês","de":"alemão","ja":"japonês"}
def translate(item,lang):
    fields={k:str(item.get(k) or "") for k in ("title","summary","article")}
    prompt=("Traduz fielmente os valores deste JSON para "+LANGUAGES[lang]+
      ". Mantém nomes, datas, números e factos, sem acrescentar informação. "+
      "Responde apenas JSON válido com as chaves title, summary, article. "+
      "Se article estiver vazio, mantém vazio. Entrada:\n"+
      json.dumps(fields,ensure_ascii=False))
    data=json.dumps({"contents":[{"parts":[{"text":prompt}]}],
       "generationConfig":{"responseMimeType":"application/json","temperature":0.1,"maxOutputTokens":4096}}).encode()
    req=urllib.request.Request(
      "https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent",
      data=data,method="POST",headers={"x-goog-api-key":KEY,"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=60) as response:
      result=json.load(response)
    raw="".join(p.get("text","") for c in result.get("candidates",[])
      for p in c.get("content",{}).get("parts",[]))
    output=json.loads(raw)
    if not isinstance(output,dict) or not all(isinstance(output.get(k),str) for k in fields):
      raise ValueError("Tradução inválida")
    if not output["title"].strip():raise ValueError("Título vazio")
    return {k:output[k] for k in fields}
def main():
    if not SOURCE.exists():raise SystemExit("Falta noticias.json")
    if not KEY:raise SystemExit("Configura GEMINI_API_KEY nos GitHub Actions Secrets")
    items=json.loads(SOURCE.read_text(encoding="utf-8")).get("items",[])
    try:cache=json.loads(DEST.read_text(encoding="utf-8"))
    except (OSError,ValueError):cache={}
    if not isinstance(cache,dict):cache={}
    valid={x.get("url") for x in items}
    cache={k:v for k,v in cache.items() if k in valid and isinstance(v,dict)}
    count=0
    for item in items:
      url=item.get("url")
      if not url:continue
      cache.setdefault(url,{})
      for lang in LANGUAGES:
        if count>=LIMIT:break
        if lang in cache[url]:continue
        try:
          cache[url][lang]=translate(item,lang)
          count+=1
          print("Traduzido",count,lang,url[:65])
          DEST.write_text(json.dumps(cache,ensure_ascii=False,indent=2),encoding="utf-8")
          time.sleep(1)
        except (ValueError,urllib.error.URLError,TimeoutError) as e:
          print("Tradução falhou:", lang, "HTTP", getattr(e, "code", "desconhecido"))
          if isinstance(e, urllib.error.HTTPError):
            # Evita repetir centenas de pedidos quando a API está indisponível.
            raise SystemExit("Gemini devolveu HTTP " + str(e.code) + ". Verifica modelo, quota ou acesso à API.")
      if count>=LIMIT:break
    DEST.write_text(json.dumps(cache,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Traduções novas:",count)
if __name__=="__main__":main()
    
