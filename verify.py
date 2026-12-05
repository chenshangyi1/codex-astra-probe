import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'
def ask(m,p,effort='high'):
    sid=str(uuid.uuid4())
    body={'model':m,'instructions':'You are Codex.','input':[{'type':'message','role':'user','content':[{'type':'input_text','text':p}]}],'tools':[],'tool_choice':'auto','parallel_tool_calls':False,'reasoning':{'effort':effort,'summary':'auto'},'store':False,'stream':True,'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop','User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    txt=''; err=None
    for a in range(3):
        try:
            with urllib.request.urlopen(req,timeout=200) as r:
                for l in r:
                    s=l.decode('utf-8','replace').strip()
                    if not s.startswith('data:'): continue
                    ds=s[5:].strip()
                    if ds=='[DONE]': break
                    try: ev=json.loads(ds)
                    except: continue
                    if ev.get('type')=='response.output_text.delta': txt+=ev.get('delta','')
            return txt.strip(),None
        except urllib.error.HTTPError as e:
            if e.code==429 and a<2: time.sleep(10); continue
            return None,'HTTP%s'%e.code
        except Exception as e:
            if a<2: time.sleep(5); continue
            return None,str(e)[:80]
    return None,'exhausted'

P1='数列 2, 6, 12, 20, 30, ? 只回答下一个数字。'
P2='从 1 到 100 的所有整数中，数字 "9" 一共出现了多少次？只回答数字。'
cases=[('gpt-5.6-sol',P1,'期望42'),('gpt-5.6-sol',P2,'期望20'),
       ('gpt-5.6-terra',P2,'期望20'),('gpt-6-astra',P2,'期望20')]
for m,p,exp in cases:
    print('### %s  %s' % (m, exp))
    for i in range(3):
        t,e=ask(m,p)
        print('   %d) %s' % (i+1, (e if e else repr(t)[:90])))
        time.sleep(3)
