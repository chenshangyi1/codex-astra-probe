import json, urllib.request, urllib.error, uuid

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.","input":[{"type":"message","role":"user",
          "content":[{"type":"input_text","text":"hi"}]}],"tools":[],"tool_choice":"auto",
          "parallel_tool_calls":False,"reasoning":{"effort":effort,"summary":"auto"},
          "store":False,"stream":True,"include":[],"prompt_cache_key":sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    try:
        with urllib.request.urlopen(req,timeout=300) as r:
            real=None; eff=None
            for l in r:
                line=l.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                ds=line[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                if ev.get('type')=='response.created':
                    resp=ev.get('response') or {}
                    real=resp.get('model'); eff=(resp.get('reasoning') or {}).get('effort')
                    break
            return ('OK', real, eff, None)
    except urllib.error.HTTPError as e:
        return ('HTTP %s'%e.code, None, None, e.read().decode('utf-8','replace')[:400])
    except Exception as e:
        return ('ERR', None, None, str(e)[:200])

for model in ['gpt-6-astra','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5','gpt-reserve']:
    print('###', model)
    for e in ['low','medium','high','xhigh','max','ultra']:
        st, real, eff, err = probe(model, e)
        if err:
            msg = err.replace('\n',' ')
            print('   %-6s -> %-9s %s' % (e, st, msg[:180]))
        else:
            print('   %-6s -> OK  实际model=%-15s 后端effort=%s' % (e, real, eff))
    print()
