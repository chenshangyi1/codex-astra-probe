import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def ask(model, prompt, effort='high'):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.",
      "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":prompt}]}],
      "tools":[],"tool_choice":"auto","parallel_tool_calls":False,
      "reasoning":{"effort":effort,"summary":"auto"},"store":False,"stream":True,
      "include":[],"prompt_cache_key":sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    real=None; text=''; err=None; rt=None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=300) as r:
                for l in r:
                    line=l.decode('utf-8','replace').strip()
                    if not line.startswith('data:'): continue
                    ds=line[5:].strip()
                    if ds=='[DONE]': break
                    try: ev=json.loads(ds)
                    except: continue
                    if ev.get('type')=='response.created': real=(ev.get('response') or {}).get('model')
                    elif ev.get('type')=='response.completed':
                        resp=ev.get('response') or {}
                        real=resp.get('model') or real
                        rt=((resp.get('usage') or {}).get('output_tokens_details') or {}).get('reasoning_tokens')
                    elif ev.get('type')=='response.output_text.delta': text+=ev.get('delta','')
            return real,text.strip(),rt,None
        except urllib.error.HTTPError as e:
            if e.code==429 and attempt<2: time.sleep(12); continue
            return None,None,None,'HTTP%s'%e.code
        except Exception as e:
            if attempt<2: time.sleep(6); continue
            return None,None,None,str(e)[:90]
    return None,None,None,'retry-exhausted'

TASKS=[
 ('P1 数列', '数列 2, 6, 12, 20, 30, ? 只回答下一个数字。', lambda t:'42' in t),
 ('P2 计数', '从 1 到 100 的所有整数中，数字 "9" 一共出现了多少次？只回答数字。', lambda t:'20' in t),
 ('P3 约束排序', '5人排队：D在E前，E在A前，A在B前，B在C前。只输出这个顺序，用空格分隔。',
   lambda t: t.replace(',','').split()[:5]==['D','E','A','B','C'] or 'DEABC' in t.replace(' ','')),
 ('P4 括号匹配', '写 Python 函数 is_valid(s) 判断只含 ()[]{} 的字符串是否合法。只输出代码。',
   lambda t: ('stack' in t.lower() or '[]' in t or 'append' in t) and 'def ' in t),
]
MODELS=['gpt-6-astra','gpt-reserve','codex-auto-review','gpt-5.6-sol','gpt-5.6-terra','gpt-5.6-luna','gpt-5.5']

print('=== D. 能力对照（high 档，7 模型 × 4 题）===')
print('%-18s %-16s %-8s %-7s %s' % ('模型','实际model','reasoning','得分','明细'))
for m in MODELS:
    score=0; detail=[]; real=None; rts=[]
    for name,p,check in TASKS:
        real,text,rt,err=ask(m,p)
        if err: detail.append(name+':ERR'); continue
        ok=check(text or '')
        score+= 1 if ok else 0
        detail.append('%s:%s' % (name.split()[0], '√' if ok else '×'))
        if rt: rts.append(rt)
        time.sleep(2)
    print('%-18s %-16s %-8s %-7s %s' % (m, real, sum(rts)//len(rts) if rts else '-', '%d/4'%score, ' '.join(detail)))
