import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'
def probe(m):
    sid=str(uuid.uuid4())
    body={'model':m,'instructions':'You are Codex.',
      'input':[{'type':'message','role':'user','content':[{'type':'input_text','text':'Reply: OK'}]}],
      'tools':[],'tool_choice':'auto','parallel_tool_calls':False,
      'reasoning':{'effort':'low','summary':'auto'},'store':False,'stream':True,
      'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    real=None; code=None; msg=None
    try:
        with urllib.request.urlopen(req,timeout=120) as r:
            for l in r:
                s=l.decode('utf-8','replace').strip()
                if not s.startswith('data:'): continue
                ds=s[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                t=ev.get('type')
                if t=='response.created': real=(ev.get('response') or {}).get('model')
                elif t=='response.completed':
                    real=(ev.get('response') or {}).get('model') or real; break
                elif t=='response.failed':
                    er=(ev.get('response') or {}).get('error') or {}
                    code=er.get('code'); msg=str(er.get('message'))[:80]; break
                elif t=='error':
                    code='error'; msg=str(ev.get('message') or ev.get('error'))[:80]; break
    except urllib.error.HTTPError as e:
        code='HTTP%s'%e.code
        try:
            j=json.loads(e.read().decode('utf-8','replace'))
            msg=(j.get('error') or {}).get('message') or j.get('detail') or ''
        except: msg=''
        msg=str(msg)[:80]
    except Exception as e:
        code='ERR'; msg=str(e)[:60]
    return real, code, msg

SLUGS=['gpt-6-astra','gpt-6','gpt-6-pro','gpt-6-mini','gpt-6-astra-wm','gpt-6-astra-thinking',
       'gpt-5.6','gpt-5.6-pro','gpt-5.6-sol-wm','gpt-5.6-terra-wm','gpt-5.6-luna-wm',
       'gpt-5-6','gpt-5.6-sol','gpt-reserve','codex-auto-review','gpt-5.5','gpt-5.5-pro']
print('=== 命名空间解析探测（顺序，间隔 3.5s）===')
print('%-26s %-18s %s' % ('请求 slug','实际 model','状态/报错'))
for s in SLUGS:
    real,code,msg=probe(s)
    if real:
        mark='原样' if real==s else '★→'+real
        print('%-26s %-18s %s' % (s, real, mark))
    else:
        print('%-26s %-18s %s %s' % (s, '(无)', code or '', msg or ''))
    time.sleep(3.5)
