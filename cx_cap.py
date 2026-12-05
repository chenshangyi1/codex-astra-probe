import json, urllib.request, urllib.error, uuid, time

d = json.load(open('auth.json'))
tok = d['tokens']['access_token']; acct = d['tokens']['account_id']
URL = 'https://chatgpt.com/backend-api/codex/responses'

def ask(model, prompt, effort='high', schema=None):
    sid = str(uuid.uuid4())
    body = {"model": model, "instructions": "You are Codex, a coding agent.",
        "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":prompt}]}],
        "tools": [], "tool_choice": "auto", "parallel_tool_calls": False,
        "reasoning": {"effort": effort, "summary": "auto"},
        "store": False, "stream": True, "include": [], "prompt_cache_key": sid}
    if schema:
        body["text"] = {"format": {"type":"json_schema","name":"out","strict":True,"schema":schema}}
    H = {'Authorization':'Bearer '+tok,'chatgpt-account-id':acct,'originator':'Codex Desktop',
         'User-Agent':'Codex/0.155.0','Content-Type':'application/json',
         'Accept':'text/event-stream','session_id':sid,'OpenAI-Beta':'responses=experimental'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H, method='POST')
    t0=time.time(); text=''; real=None; usage=None; err=None; reasoning=''
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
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
                    resp=ev.get('response') or {}
                    real=resp.get('model') or real; usage=resp.get('usage')
                elif t=='response.output_text.delta': text+=ev.get('delta','')
                elif t=='response.reasoning_summary_text.delta': reasoning+=ev.get('delta','')
                elif t in ('error','response.failed'): err=json.dumps(ev,ensure_ascii=False)[:200]
    except urllib.error.HTTPError as e:
        err='HTTP %s %s' % (e.code, e.read().decode('utf-8','replace')[:200])
    except Exception as e:
        err=str(e)[:200]
    rt = (usage or {}).get('output_tokens_details',{}).get('reasoning_tokens')
    return {'real':real,'text':text.strip(),'reasoning_tokens':rt,
            'out':(usage or {}).get('output_tokens'),'in':(usage or {}).get('input_tokens'),
            'lat':round(time.time()-t0,1),'err':err}

TESTS = [
 ('T1 自证身份', '你是什么模型？只回答你的模型标识符（一个词），不要解释。'),
 ('T2 逻辑推理', '农夫带狼、羊、白菜过河，船每次只能带一样，狼羊不能单独留一起，羊菜不能单独留一起。最少需要几次渡河？只回答数字。'),
 ('T3 计数陷阱', '一个池塘里的睡莲每天面积翻倍，48天覆盖整个池塘。覆盖一半需要多少天？只回答数字。'),
 ('T4 代码', '用 Python 写一个函数 longest_palindrome(s) 返回最长回文子串。只输出代码，不要解释。'),
 ('T5 数学', '求 1 到 1000 中所有既不是 3 的倍数也不是 5 的倍数的整数之和。只回答数字。'),
 ('T6 指令遵循', '严格按格式输出：第一行写 BEGIN，第二行写恰好 7 个字母 A，第三行写 END。不要其他内容。'),
]

for model in ['gpt-6-astra','gpt-5.6-sol']:
    print('#'*70)
    print('### 客户端选择:', model)
    for name, p in TESTS:
        r = ask(model, p, 'high')
        print('-'*70)
        print('%s | 实际model=%s | in=%s out=%s reasoning=%s | %.1fs' % (
            name, r['real'], r['in'], r['out'], r['reasoning_tokens'], r['lat']))
        if r['err']: print('  ERROR:', r['err'])
        print('  ->', repr(r['text'][:400]))
