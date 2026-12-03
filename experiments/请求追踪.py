"""无网络：通过正式 REST 路由及真实检索器，记录一次模拟生成的输入/输出契约。

需要后端 requirements；不加载 .env。--save 写确定性记录；--check 比对记录。
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_TEMP_DATA = tempfile.TemporaryDirectory(prefix='learnflow-request-trace-')
os.environ.update(
    LLM_PROVIDER='mock', DEEPSEEK_API_KEY='', APP_ACCESS_TOKEN='',
    COURSE_PATH=str(Path(_TEMP_DATA.name) / 'courses.json'),
    CORPUS_PATH=str(Path(_TEMP_DATA.name) / 'corpus.json'),
)
sys.path.insert(0, str(HERE.parent / 'backend'))

from fastapi.testclient import TestClient
from llm.mock_provider import MockProvider
from main import app, get_reasoning_orchestrator
from reasoning.orchestrator import ReasoningOrchestrator


class RecordingMock(MockProvider):
    def __init__(self):
        self.fault = None
        self.calls = []

    async def chat(self, messages, *, thinking=False, json_output=False):
        self.calls.append(copy.deepcopy(messages))
        response = await super().chat(messages, thinking=thinking, json_output=json_output)
        if self.fault:
            content = json.loads(response.content)
            if self.fault == 'invalid-end':
                content['steps'][-1]['kind'] = 'derive'
            elif self.fault in ('mixed-ids', 'only-unknown'):
                for step in content['steps']:
                    ids = step['citation_ids']
                    if ids:
                        step['citation_ids'] = (ids if self.fault == 'mixed-ids' else []) + ['cite-absent']
            else:
                raise ValueError(self.fault)
            response.content = json.dumps(content, ensure_ascii=False)
        return response


def trace():
    provider = RecordingMock()
    app.dependency_overrides[get_reasoning_orchestrator] = lambda: ReasoningOrchestrator(provider)
    rows = []
    correct = '从 i-1 到 i 存在 RAW 真依赖，距离为 1；各轮不能任意并行，应按序执行。'
    wrong = '每轮都可以任意并行执行。'
    try:
        with TestClient(app) as c:
            prompt = c.get('/api/v1/questions/dep-002').raise_for_status().json()['prompt']
            for label, strategy, answer, fault in (
                ('无检索对照', 'structured', correct, None), ('检索与正确初答', 'rag_structured', correct, None),
                ('只改变初答', 'rag_structured', wrong, None), ('混合引用', 'rag_structured', correct, 'mixed-ids'),
                ('仅未知引用', 'rag_structured', correct, 'only-unknown'), ('缺失末步结论', 'rag_structured', correct, 'invalid-end'),
            ):
                provider.fault = fault
                r = c.post('/api/v1/reasoning/runs', json=dict(question_id='dep-002', question=prompt,
                           strategy=strategy, learner_answer=answer, thinking=False))
                payload, messages = r.json(), provider.calls[-1]
                ids = [x.split(']',1)[0][1:] for x in messages[1]['content'].splitlines() if x.startswith('[cite-')]
                signature = json.dumps(messages,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
                row = dict(case=label, strategy=strategy, fault=fault, status_code=r.status_code, learner_answer=answer,
                           messages_sha256=hashlib.sha256(signature).hexdigest(), prompt_citations=ids)
                if r.is_success:
                    row.update(candidates=[{'id':p['id'],'score':p['score']} for p in payload['citations']],
                               linked=[s['citation_ids'] for s in payload['steps']],
                               uncertain=[s['sequence'] for s in payload['steps'] if s['status']=='uncertain'],
                               learner_status=payload['learner_verification']['status'])
                else:
                    row['error'] = payload['detail']
                rows.append(row)
    finally:
        app.dependency_overrides.pop(get_reasoning_orchestrator, None)
    baseline, rag, changed, mixed, unknown, invalid = rows
    assert [r['status_code'] for r in rows] == [200]*5+[502]
    assert not baseline['prompt_citations'] and rag['prompt_citations'] == [p['id'] for p in rag['candidates']]
    assert rag['messages_sha256'] == changed['messages_sha256'] != baseline['messages_sha256']
    assert (rag['learner_status'],changed['learner_status']) == ('pass','fail')
    assert mixed['linked'] == rag['linked'] and any(mixed['linked'])
    assert not any(unknown['linked']) and unknown['uncertain'] == [1]
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    g = parser.add_mutually_exclusive_group(); g.add_argument('--save',action='store_true'); g.add_argument('--check',action='store_true')
    args = parser.parse_args(); rows = trace(); file = HERE/'请求追踪记录.json'
    if args.save: file.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if args.check and rows != json.loads(file.read_text(encoding='utf8')): raise SystemExit('追踪结果与记录不同')
    for r in rows: print(r['case'], r['status_code'], r['messages_sha256'][:12], r.get('learner_status'), r.get('linked'), r.get('uncertain'))
    print('RAG 候选：',rows[1]['candidates'])
