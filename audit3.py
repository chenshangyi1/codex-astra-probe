import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort='low', tier='__none__'):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.",
      "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Reply: OK"}]}],
      "tools":[],"tool_choice":"auto","parallel_tool_calls":False,
      "reasoning":{"effort":effort,"summary":"auto"},"store":False,"stream":True,
      "include":[],"prompt_cache_key":sid}
    if tier!='__none__': body["service_tier"]=tier
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    real=eff=None; stier=None; err=None; code=None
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
                    eff=(resp.get('reasoning') or {}).get('effort'); break
    except urllib.error.HTTPError as e:
        code=e.code
        try: err=json.loads(e.read().decode('utf-8','replace')).get('error',{}).get('message','')[:110]
        except: err=''
    except Exception as e: err=str(e)[:110]
    return real,eff,stier,code,err

print('=== C. service_tier 速度档位审计（带节流）===')
for m in ['gpt-6-astra','gpt-5.6-sol','gpt-5.5']:
    print('###', m)
    for t in ['__none__','auto','default','priority','fast','flex']:
        real,eff,stier,code,err=probe(m,'low',t)
        label='(不发)' if t=='__none__' else t
        if code: print('   %-9s HTTP%s  %s' % (label, code, err))
        else: print('   %-9s OK  回显service_tier=%s  实际model=%s' % (label, stier, real))
        time.sleep(3)
    print()
