import json, urllib.request, urllib.error, uuid, sys

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def call(model, prompt='Reply with exactly: OK'):
    sid = str(uuid.uuid4())
    body = {
        "model": model,
        "instructions": "You are Codex, a coding agent.",
        "input": [{"type":"message","role":"user",
                   "content":[{"type":"input_text","text":prompt}]}],
        "tools": [], "tool_choice": "auto", "parallel_tool_calls": False,
        "reasoning": {"effort": "low", "summary": "auto"},
        "store": False, "stream": True, "include": [],
        "prompt_cache_key": sid,
    }
    H = {
        'Authorization':'Bearer '+tok, 'chatgpt-account-id':acct,
        'originator':'Codex Desktop','User-Agent':'Codex/0.155.0',
        'Content-Type':'application/json','Accept':'text/event-stream',
        'session_id': sid, 'OpenAI-Beta':'responses=experimental',
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H, method='POST')
    out = {'model_sent': model, 'created_model': None, 'completed_model': None,
           'fingerprint': None, 'usage': None, 'text': '', 'status': None, 'err': None,
           'resp_headers': {}}
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            out['status'] = r.status
            out['resp_headers'] = {k.lower(): v for k, v in r.headers.items()
                                   if k.lower() in ('x-request-id','openai-processing-ms','cf-ray','x-oai-request-id')}
            for raw in r:
                line = raw.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                data = line[5:].strip()
                if data == '[DONE]': break
                try: ev = json.loads(data)
                except: continue
                t = ev.get('type')
                if t == 'response.created':
                    resp = ev.get('response', {})
                    out['created_model'] = resp.get('model')
                    out['fingerprint'] = resp.get('system_fingerprint')
                elif t == 'response.completed':
                    resp = ev.get('response', {})
                    out['completed_model'] = resp.get('model')
                    out['fingerprint'] = resp.get('system_fingerprint') or out['fingerprint']
                    out['usage'] = resp.get('usage')
                elif t == 'response.output_text.delta':
                    out['text'] += ev.get('delta','')
                elif t in ('error','response.failed'):
                    out['err'] = json.dumps(ev, ensure_ascii=False)[:400]
    except urllib.error.HTTPError as e:
        out['status'] = e.code
        out['err'] = e.read().decode('utf-8','replace')[:500]
    except Exception as e:
        out['err'] = str(e)[:300]
    return out

models = sys.argv[1:] or ['gpt-6-astra','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5']
results = []
for m in models:
    r = call(m)
    results.append(r)
    print('='*66)
    print('SENT model   :', r['model_sent'])
    print('HTTP         :', r['status'], r['resp_headers'])
    print('created.model:', r['created_model'])
    print('completed.mod:', r['completed_model'])
    print('fingerprint  :', r['fingerprint'])
    print('usage        :', json.dumps(r['usage'], ensure_ascii=False) if r['usage'] else None)
    print('text         :', repr(r['text'][:120]))
    if r['err']: print('ERROR        :', r['err'])
json.dump(results, open('/tmp/cx_results.json','w'), ensure_ascii=False, indent=2)
