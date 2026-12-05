import json, urllib.request, urllib.error, uuid
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort='low', tier=None):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.",
      "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Reply: OK"}]}],
      "tools":[],"tool_choice":"auto","parallel_tool_calls":False,
      "reasoning":{"effort":effort,"summary":"auto"},"store":False,"stream":True,
      "include":[],"prompt_cache_key":sid}
    if tier is not None: body["service_tier"]=tier
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    real=eff=None; stier=None; err=None
    try:
        with urllib.request.urlopen(req,timeout=300) as r:
            for l in r:
                line=l.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                ds=line[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                if ev.get('type')=='response.created':
                    resp=ev.get('response') or {}
                    real=resp.get('model'); stier=resp.get('service_tier')
                    eff=(resp.get('reasoning') or {}).get('effort')
                    break
    except urllib.error.HTTPError as e: err='HTTP%s %s'%(e.code,e.read().decode('utf-8','replace')[:130].replace('\n',' '))
    except Exception as e: err=str(e)[:130]
    return real,eff,stier,err

MODELS=['gpt-6-astra','gpt-reserve','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5','codex-auto-review']
print('=== B. 推理档位透传审计（请求 effort -> 后端回显 effort）===')
print('%-18s %s' % ('模型', '  '.join('%-7s'%e for e in ['low','medium','high','xhigh','max'])))
for m in MODELS:
    cells=[]
    for e in ['low','medium','high','xhigh','max']:
        real,eff,stier,err=probe(m,e)
        if err: cells.append('ERR')
        elif eff==e: cells.append('OK')
        else: cells.append('%s->%s'%(e,eff))
    print('%-18s %s' % (m, '  '.join('%-7s'%c for c in cells)))

print()
print('=== C. service_tier 速度档位审计 ===')
print('%-18s %s' % ('模型', '  '.join('%-22s'%t for t in ['(不发)','auto','default','priority','fast','flex'])))
for m in MODELS:
    cells=[]
    for t in [None,'auto','default','priority','fast','flex']:
        real,eff,stier,err=probe(m,'low',t)
        if err: cells.append('拒绝')
        else: cells.append('回显=%s'%stier)
    print('%-18s %s' % (m, '  '.join('%-22s'%c for c in cells)))
