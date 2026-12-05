import json, urllib.request, urllib.error, uuid

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort='low'):
    sid = str(uuid.uuid4())
    body = {"model": model, "instructions": "You are Codex, a coding agent.",
        "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Reply with exactly: OK"}]}],
        "tools": [], "tool_choice": "auto", "parallel_tool_calls": False,
        "reasoning": {"effort": effort, "summary": "auto"},
        "store": False, "stream": True, "include": [], "prompt_cache_key": sid}
    H = {'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
         'User-Agent':'Codex/0.155.0','Content-Type':'application/json',
         'Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H, method='POST')
    created=None
    with urllib.request.urlopen(req, timeout=180) as r:
        hd={k.lower():v for k,v in r.headers.items()}
        for l in r:
            line=l.decode('utf-8','replace').strip()
            if not line.startswith('data:'): continue
            ds=line[5:].strip()
            if ds=='[DONE]': break
            try: ev=json.loads(ds)
            except: continue
            if ev.get('type')=='response.created': created=ev.get('response')
            if ev.get('type')=='response.completed': break
    return hd, created

keys=['x-codex-plan-type','x-codex-active-limit','x-codex-safety-buffering-enabled',
      'x-codex-safety-buffering-faster-model','x-codex-primary-used-percent','x-models-etag']
print('%-16s %-14s %-14s %-16s' % ('SENT','resp.model','faster-model','active-limit'))
for m in ['gpt-6-astra','gpt-reserve','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5']:
    try:
        hd,c = probe(m)
        print('%-16s %-14s %-14s %-16s' % (m, c.get('model'),
              hd.get('x-codex-safety-buffering-faster-model','-'), hd.get('x-codex-active-limit','-')))
    except Exception as e:
        print('%-16s ERROR %s' % (m, str(e)[:90]))
print()
hd,c = probe('gpt-6-astra')
print('Astra 完整 x-codex-* 头:')
for k in sorted(hd):
    if k.startswith('x-codex') or k.startswith('x-models'):
        print('  %s = %s' % (k, hd[k]))
