import json, urllib.request, urllib.error, uuid, sys

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def call(model, effort='low', prompt='Reply with exactly: OK'):
    sid = str(uuid.uuid4())
    body = {"model": model, "instructions": "You are Codex, a coding agent.",
        "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":prompt}]}],
        "tools": [], "tool_choice": "auto", "parallel_tool_calls": False,
        "reasoning": {"effort": effort, "summary": "auto"},
        "store": False, "stream": True, "include": [], "prompt_cache_key": sid}
    H = {'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
         'User-Agent':'Codex/0.155.0','Content-Type':'application/json',
         'Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H, method='POST')
    cm=dm=None; err=None; status=None
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            status=r.status
            for raw in r:
                line=raw.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                ds=line[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                t=ev.get('type')
                if t=='response.created': cm=(ev.get('response') or {}).get('model')
                elif t=='response.completed': dm=(ev.get('response') or {}).get('model')
                elif t in ('error','response.failed'): err=json.dumps(ev,ensure_ascii=False)[:250]
    except urllib.error.HTTPError as e:
        status=e.code; err=e.read().decode('utf-8','replace')[:250]
    except Exception as e:
        err=str(e)[:200]
    return status, cm, dm, err

print('%-16s %-8s %-6s %-18s %-18s %s' % ('SENT','EFFORT','HTTP','created.model','completed.model','note'))
tests=[('gpt-6-astra','low'),('gpt-6-astra','low'),('gpt-6-astra','low'),
       ('gpt-6-astra','high'),('gpt-reserve','low'),('gpt-reserve','high'),
       ('gpt-5.6-sol','high'),('gpt-5.6-terra','high'),('gpt-5.6-luna','high'),('gpt-5.5','high')]
for m,e in tests:
    s,cm,dm,err=call(m,e)
    note=''
    if cm and cm!=m: note='<== 被重映射!'
    if err: note=(note+' ERR: '+err.replace('\n',' ')[:110])
    print('%-16s %-8s %-6s %-18s %-18s %s' % (m,e,s,cm,dm,note))
