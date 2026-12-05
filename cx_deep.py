import json, urllib.request, urllib.error, uuid, time, base64, os, glob

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def ask(model, content, effort='high', fmt=None, instructions="You are Codex, a coding agent."):
    sid = str(uuid.uuid4())
    body = {"model": model, "instructions": instructions,
        "input":[{"type":"message","role":"user","content":content}],
        "tools": [], "tool_choice":"auto", "parallel_tool_calls": False,
        "reasoning": {"effort": effort, "summary":"auto"},
        "store": False, "stream": True, "include": [], "prompt_cache_key": sid}
    if fmt: body["text"] = {"format": fmt}
    H = {'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
         'User-Agent':'Codex/0.155.0','Content-Type':'application/json',
         'Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H, method='POST')
    t0=time.time(); text=''; real=None; usage=None; err=None
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            for l in r:
                line=l.decode('utf-8','replace').strip()
                if not line.startswith('data:'): continue
                ds=line[5:].strip()
                if ds=='[DONE]': break
                try: ev=json.loads(ds)
                except: continue
                t=ev.get('type')
                if t=='response.created': real=(ev.get('response') or {}).get('model')
                elif t=='response.completed':
                    resp=ev.get('response') or {}; real=resp.get('model') or real; usage=resp.get('usage')
                elif t=='response.output_text.delta': text+=ev.get('delta','')
                elif t in ('error','response.failed'): err=json.dumps(ev,ensure_ascii=False)[:250]
    except urllib.error.HTTPError as e:
        err='HTTP %s %s'%(e.code, e.read().decode('utf-8','replace')[:220])
    except Exception as e: err=str(e)[:200]
    rt=(usage or {}).get('output_tokens_details',{}).get('reasoning_tokens')
    return dict(real=real,text=text.strip(),rt=rt,out=(usage or {}).get('output_tokens'),
                lat=round(time.time()-t0,1),err=err)

print('=== A. 推理档位扩展（同一难题，gpt-6-astra 名义）===')
Q='一个整数数组，找出和最大的连续子数组并给出起止下标；如果存在多个同样最大的，返回最长的那个。简述你的算法和复杂度，不超过80字。'
print('%-8s %-16s %-6s %-8s %s' % ('EFFORT','实际model','out','reason','lat'))
for e in ['low','medium','high','xhigh','max','ultra']:
    r=ask('gpt-6-astra',[{"type":"input_text","text":Q}],e)
    print('%-8s %-16s %-6s %-8s %s %s' % (e,r['real'],r['out'],r['rt'],r['lat'],
          ('ERR:'+r['err'][:70]) if r['err'] else ''))

print()
print('=== B. 结构化输出 (json_schema strict) ===')
schema={"type":"object","properties":{"name":{"type":"string"},"age":{"type":"integer"},
        "skills":{"type":"array","items":{"type":"string"}}},"required":["name","age","skills"],
        "additionalProperties":False}
r=ask('gpt-6-astra',[{"type":"input_text","text":"生成一个虚构程序员档案：姓名张三，年龄30，技能3个。"}],
      'low',fmt={"type":"json_schema","name":"profile","strict":True,"schema":schema})
print('实际model=%s | out=%s | lat=%s' % (r['real'],r['out'],r['lat']))
print('输出:', r['text'][:300])
if r['err']: print('ERR:', r['err'])

print()
print('=== C. 视觉输入（图片）===')
imgs = sorted(glob.glob(os.path.expanduser('~/.codex/generated_images/**/*.png'), recursive=True))
if imgs:
    p=imgs[-1]; b=base64.b64encode(open(p,'rb').read()).decode()
    print('使用图片:', p, '大小 %.1fKB' % (os.path.getsize(p)/1024))
    r=ask('gpt-6-astra',[{"type":"input_text","text":"用一句话描述这张图片的主要内容。"},
        {"type":"input_image","image_url":"data:image/png;base64,"+b}],'low')
    print('实际model=%s | in=%s out=%s' % (r['real'],None,r['out']))
    print('描述:', r['text'][:300])
    if r['err']: print('ERR:', r['err'][:300])
else:
    print('未找到本地 PNG 测试图')
