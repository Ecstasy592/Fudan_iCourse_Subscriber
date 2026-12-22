"""只使用 ModelScope 测试短回复，不发送课程材料或邮件。"""
import os
import requests

CANDIDATES = [
    'Qwen/Qwen4-35B-A3B','MiniMax/MiniMax-M3','stepfun-ai/Step-3.7-Flash',
    'ZhipuAI/GLM-4.7-Flash','stepfun-ai/Step-5-Preview','nex-agi/Nex-N2.5-Pro',
    'deepseek-ai/DeepSeek-V4.1-Flash-1017','XingChen-AGI/Xing4.1-Preview',
    'stepfun-ai/Step-3.5-Flash','nex-agi/Nex-N2.5-mini','early-access/EA-29B-A4B'
]
def probe(model):
    try:
        resp=requests.post('https://api-inference.modelscope.cn/v1/chat/completions',
            headers={'Authorization':'Bearer '+os.environ['DASHSCOPE_API_KEY']},
            json={'model':model,'messages':[{'role':'user','content':'只回复数字：21加22等于几？'}],
                  'enable_thinking':False,'max_tokens':256}, timeout=(8,30),allow_redirects=False)
        if resp.status_code!=200:
            return 'HTTP'+str(resp.status_code)
        choice=resp.json()['choices'][0]
        return 'PASS' if '43' in (choice['message']['content'] or '') else 'NO_ANSWER'
    except Exception as exc:
        return type(exc).__name__

if __name__=='__main__':
    passed=[]
    for model in CANDIDATES:
        state=probe(model)
        print('PROBE',model,state,flush=True)
        if state=='PASS':passed.append(model)
        if len(passed)>=5:break
        if state=='HTTP401':break
    if not passed:raise SystemExit('No available ModelScope models')
