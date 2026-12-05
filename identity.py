import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def probe(model, effort='low'):
    sid=str(uuid.uuid4())
    body={'model':model,'instructions':'You are Codex.',
      'input':[{'type':'message','role':'user','content':[{'type':'input_text','text':'Reply: OK'}]}],
      'tools':[],'tool_choice':'auto','parallel_tool_calls':False,
      'reasoning':{'effort':effort,'summary':'auto'},'store':False,'stream':True,
      'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    real=None; fail=None
    try:
        with urllib.request.urlopen(req,timeout=200) as r:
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
                    resp=ev.get('response') or {}
                    real=resp.get('model') or real; break
                elif t=='response.failed':
                    resp=ev.get('response') or {}
                    er=resp.get('error') or {}
                    fail='%s/%s: %s' % (er.get('type'), er.get('code'), str(er.get('message'))[:70])
                    break
                elif t=='error':
                    fail=str(ev.get('message') or ev.get('error'))[:90]; break
    except urllib.error.HTTPError as e:
        fail='HTTP%s'%e.code
    except Exception as e:
        fail=str(e)[:70]
    return real, fail

MODELS=['gpt-6-astra','gpt-reserve','codex-auto-review','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5']
N=5
print('=== 模型身份审计：每个模型发 %d 次，看 response.model 到底是谁 ===' % N)
print()
summary={}
for m in MODELS:
    hits={}; fails=[]
    for i in range(N):
        real,fail=probe(m)
        if real: hits[real]=hits.get(real,0)+1
        else: fails.append(fail)
        time.sleep(2.5)
    summary[m]=hits
    verd = '降级 → %s' % ','.join(hits) if (hits and list(hits)!=[m]) else ('一致' if hits else '全部失败')
    print('%-18s %-30s %s' % (m, json.dumps(hits,ensure_ascii=False), verd))
    if fails: print('%-18s   （失败 %d 次: %s）' % ('', len(fails), fails[0]))
print()
print('=== 结论表 ===')
for m in MODELS:
    h=summary[m]
    if not h: print('%-18s -> (无成功样本)' % m); continue
    real=list(h)[0]
    print('%-18s -> %-16s %s' % (m, real, '★ 被静默重映射' if real!=m else '原样'))
