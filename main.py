"""只使用 ModelScope 测试短回复，不发送课程材料或邮件。"""
import os
import requests

CANDIDATES = [
    'deepseek-ai/DeepSeek-V4.1-Flash-1214',
    'deepseek-ai/DeepSeek-V4-Pro',
    'Qwen/Qwen3.5-397B-A17B',
    'Qwen/Qwen3.5-122B-A10B',
    'Qwen/Qwen3.5-35B-A3B',
    'Qwen/Qwen3.5-27B',
    'Qwen/Qwen3.8-Flash-Next',
    'Qwen/Qwen3.8-27B',
    'ZhipuAI/GLM-5.2',
    'moonshotai/Kimi-K3.1-Pro',
    'deepseek-ai/DeepSeek-V4-Flash-0731',
    'deepseek-ai/DeepSeek-V4-Pro-0813',
    'deepseek-ai/DeepSeek-V4.1-Flash',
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
