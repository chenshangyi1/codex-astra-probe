import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort='low', tier=None, prompt='Reply with exactly: OK'):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.",
      "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":prompt}]}],
      "tools":[],"tool_choice":"auto","parallel_tool_calls":False,
      "reasoning":{"effort":effort,"summary":"auto"},"store":False,"stream":True,
      "include":[],"prompt_cache_key":sid}
    if tier: body["service_tier"]=tier
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    t0=time.time(); real=None; eff=None; stier=None; hd={}; err=None; rt=None
    try:
        with urllib.request.urlopen(req,timeout=300) as r:
            hd={k.lower():v for k,v in r.headers.items()}
            for l in r:
                line=l.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                ds=line[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                t=ev.get('type')
                if t=='response.created':
                    resp=ev.get('response') or {}
                    real=resp.get('model'); stier=resp.get('service_tier')
                    eff=(resp.get('reasoning') or {}).get('effort')
                elif t=='response.completed':
                    resp=ev.get('response') or {}
                    real=resp.get('model') or real; stier=resp.get('service_tier') or stier
                    u=resp.get('usage') or {}
                    rt=u.get('output_tokens_details',{}).get('reasoning_tokens')
                elif t in ('error','response.failed'): err=json.dumps(ev,ensure_ascii=False)[:180]
    except urllib.error.HTTPError as e: err='HTTP %s %s'%(e.code, e.read().decode('utf-8','replace')[:160])
    except Exception as e: err=str(e)[:150]
    return dict(real=real,eff=eff,stier=stier,rt=rt,
                faster=hd.get('x-codex-safety-buffering-faster-model'),
                sbuf=hd.get('x-codex-safety-buffering-enabled'),
                lat=round(time.time()-t0,1),err=err)

MODELS=['gpt-6-astra','gpt-reserve','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5','codex-auto-review']
print('=== A. 模型名映射 + 安全缓冲头（每模型 3 次）===')
print('%-18s %-16s %-9s %-12s %s' % ('请求','实际model','一致?','safety-faster','备注'))
for m in MODELS:
    reals=[]; fasters=set(); err=None
    for _ in range(3):
        r=probe(m,'low')
        if r['err']: err=r['err']; break
        reals.append(r['real']); fasters.add(r['faster'])
    if err:
        print('%-18s ERROR: %s' % (m, err.replace('\n',' ')[:110])); continue
    ok = all(x==m for x in reals)
    uniq=set(reals)
    print('%-18s %-16s %-9s %-12s %s' % (m, ','.join(sorted(uniq)), '是' if ok else '否 <<<',
          ','.join(sorted(str(x) for x in fasters)), ''))
