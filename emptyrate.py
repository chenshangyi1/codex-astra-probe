import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'

def run(model, prompt, effort='high', instr='You are Codex, a coding agent.'):
    sid=str(uuid.uuid4())
    body={'model':model,'instructions':instr,'input':[{'type':'message','role':'user','content':[{'type':'input_text','text':prompt}]}],
      'tools':[],'tool_choice':'auto','parallel_tool_calls':False,'reasoning':{'effort':effort,'summary':'auto'},
      'store':False,'stream':True,'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop','User-Agent':'Codex/0.155.0',
       'Content-Type':'application/json','Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    text=''; status=None; fail=None; outs=None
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
                if t=='response.output_text.delta': text+=ev.get('delta','')
                elif t=='response.completed':
                    resp=ev.get('response') or {}
                    status=resp.get('status'); outs=len(resp.get('output') or [])
                elif t=='response.failed':
                    resp=ev.get('response') or {}
                    fail=(resp.get('error') or {}).get('code')
    except urllib.error.HTTPError as e: fail='HTTP%s'%e.code
    except Exception as e: fail=str(e)[:60]
    return text.strip(), status, outs, fail

P2='从 1 到 100 的所有整数中，数字 "9" 一共出现了多少次？只回答数字。'
CTRL='2 加 2 等于几？只回答数字。'
print('=== 空输出 / 失败率（每格 4 次）===')
print('%-18s %-12s %-10s %s' % ('模型','问题','effort','结果'))
for m in ['gpt-5.6-sol','gpt-5.6-luna']:
    for label,p,eff in [('P2计数',P2,'high'),('控制题',CTRL,'high'),('P2低档',P2,'low')]:
        res=[]
        for i in range(4):
            t,st,outs,f=run(m,p,eff)
            if f: res.append('失败:%s'%f)
            elif t: res.append('有输出')
            else: res.append('空输出(status=%s,output项=%s)'%(st,outs))
            time.sleep(4)
        print('%-18s %-12s %-10s %s' % (m, label, eff, ' | '.join(res)))
