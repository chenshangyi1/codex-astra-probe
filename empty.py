import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'
def dump(m,p,effort='high'):
    sid=str(uuid.uuid4())
    body={'model':m,'instructions':'You are Codex.','input':[{'type':'message','role':'user','content':[{'type':'input_text','text':p}]}],'tools':[],'tool_choice':'auto','parallel_tool_calls':False,'reasoning':{'effort':effort,'summary':'auto'},'store':False,'stream':True,'include':[],'prompt_cache_key':sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop','User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    types=[]; text=''; done=None; err=None
    try:
        with urllib.request.urlopen(req,timeout=200) as r:
            for l in r:
                s=l.decode('utf-8','replace').strip()
                if not s.startswith('data:'): continue
                ds=s[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                t=ev.get('type'); types.append(t)
                if t=='response.output_text.delta': text+=ev.get('delta','')
                if t=='response.completed': done=ev.get('response')
                if t in ('error','response.failed'): err=json.dumps(ev,ensure_ascii=False)[:300]
    except urllib.error.HTTPError as e: err='HTTP%s'%e.code
    return types,text,done,err

P='数列 2, 6, 12, 20, 30, ? 只回答下一个数字。'
for i in range(4):
    types,text,done,err=dump('gpt-5.6-sol',P)
    print('--- 第%d次 ---' % (i+1))
    print('  事件类型:', types)
    print('  文本    :', repr(text[:80]))
    if done:
        print('  状态=%s  incomplete=%s  model=%s  out_tokens=%s reasoning=%s' % (
            done.get('status'), json.dumps(done.get('incomplete_details'),ensure_ascii=False),
            done.get('model'), (done.get('usage') or {}).get('output_tokens'),
            ((done.get('usage') or {}).get('output_tokens_details') or {}).get('reasoning_tokens')))
        outs=done.get('output') or []
        for o in outs:
            print('   output项: type=%s role=%s content=%s' % (o.get('type'), o.get('role'),
                  json.dumps(o.get('content'),ensure_ascii=False)[:160]))
    if err: print('  ERR:', err[:200])
    time.sleep(3)
