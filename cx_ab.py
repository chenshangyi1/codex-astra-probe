import json, urllib.request, urllib.error, uuid, time
d=json.load(open('auth.json')); tok=d['tokens']['access_token']; acct=d['tokens']['account_id']
URL='https://chatgpt.com/backend-api/codex/responses'
def ask(model,effort='high'):
    sid=str(uuid.uuid4())
    body={"model":model,"instructions":"You are Codex.",
      "input":[{"type":"message","role":"user","content":[{"type":"input_text",
      "text":"简述快速排序的分区过程，不超过60字。"}]}],
      "tools":[],"tool_choice":"auto","parallel_tool_calls":False,
      "reasoning":{"effort":effort,"summary":"auto"},"store":False,"stream":True,
      "include":[],"prompt_cache_key":sid}
    H={'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
       'User-Agent':'Codex/0.155.0','Content-Type':'application/json','Accept':'text/event-stream',
       'session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=H,method='POST')
    t0=time.time(); real=None; usage=None; text=''
    with urllib.request.urlopen(req,timeout=300) as r:
        for l in r:
            line=l.decode('utf-8','replace').strip()
            if not line.startswith('data:'): continue
            ds=line[5:].strip()
            if ds=='[DONE]': break
            try: ev=json.loads(ds)
            except: continue
            if ev.get('type')=='response.created': real=(ev.get('response') or {}).get('model')
            if ev.get('type')=='response.completed':
                resp=ev.get('response') or {}; real=resp.get('model') or real; usage=resp.get('usage')
            if ev.get('type')=='response.output_text.delta': text+=ev.get('delta','')
    return real,(usage or {}).get('output_tokens'),(usage or {}).get('output_tokens_details',{}).get('reasoning_tokens'),round(time.time()-t0,1),text

for label in ['gpt-6-astra','gpt-5.6-luna']:
    print('### 客户端选择 %s' % label)
    for i in range(3):
        real,o,rt,lat,txt=ask(label)
        print('  第%d次: 实际model=%-15s out=%-5s reasoning=%-5s %.1fs' % (i+1,real,o,rt,lat))
    print()
