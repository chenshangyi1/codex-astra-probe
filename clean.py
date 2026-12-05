import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'
def one(m,p):
    sid=str(uuid.uuid4())
    body={'model':m,'instructions':'You are Codex, a coding agent.','input':[{'type':'message','role':'user','content':[{'type':'input_text','text':p}]}],'tools':[],'tool_choice':'auto','parallel_tool_calls':False,'reasoning':{'effort':'high','summary':'auto'},'store':False,'stream':True,'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop','User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    txt=''; fail=None; st=None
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
                if t=='response.output_text.delta': txt+=ev.get('delta','')
                elif t=='response.completed': st=(ev.get('response') or {}).get('status')
                elif t=='response.failed': fail=((ev.get('response') or {}).get('error') or {}).get('code')
    except urllib.error.HTTPError as e: fail='HTTP%s'%e.code
    except Exception as e: fail=str(e)[:50]
    return txt.strip(), st, fail

P='从 1 到 100 的所有整数中，数字 "9" 一共出现了多少次？只回答数字。'
print('=== 无并发顺序测试（每次间隔 6 秒，共 8 次）===')
ok=0; empty=0; failed=0
for i in range(8):
    t,st,f=one('gpt-5.6-sol',P)
    if f: failed+=1; tag='失败:'+f
    elif t: ok+=1; tag='有输出: '+repr(t)[:30]
    else: empty+=1; tag='空输出(status=%s)'%st
    print('  %d) %s' % (i+1, tag))
    time.sleep(6)
print()
print('成功 %d / 空输出 %d / 失败 %d  （共 8 次，无并发）' % (ok, empty, failed))
