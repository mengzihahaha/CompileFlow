"""受控练习的离线调度实验；Python 3.10+ 标准库，无模型、网络或学生数据。

python 教学决策回放.py           # 打印终点计数
python 教学决策回放.py --check   # 比对已交付记录；--save 可重新生成记录
"""
import argparse
import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path


OUTPUT = Path(__file__).with_name('教学决策记录.json')
TASKS = {
    'loop': {
        'A': {'source': 'A', 'lag': 1}, 'B': {'source': 'B', 'lag': 1},
        'C': {'source': 'A', 'lag': 2},
    },
    'variance': {
        'A': {'values': [2, 4, 6], 'purpose': 'population'},
        'B': {'values': [2, 4, 6], 'purpose': 'unbiased'},
        'C': {'values': [1, 3, 5, 7], 'purpose': 'unbiased'},
    },
}
# 教师可替换的局部练习或后继目标编号；实验只推荐，不执行这些活动。
TARGETS = {
    'loop': ('identify-read-write-pair', 'compare-orderings', 'plan-vector-transformation'),
    'variance': ('choose-denominator', 'recompute-variance', 'interpret-dispersion-in-context'),
}


def number(value):
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        return None


def compare_number(value, reference):
    parsed = number(value)
    return None if parsed is None else parsed == reference


def grade(course, variant, answer, basis):
    """返回结论和依据两个独立三值；不从自然语言或预期动作读取标签。"""
    task = TASKS[course][variant]
    if course == 'loop':
        lag, read = task['lag'], task['source']
        domain = range(lag, lag + 4)
        # 每轮写 A[i]，读 source[i-lag] 和不别名的只读 C[i]。
        edges = {(j, i) for j in domain for i in domain
                 if j < i and read == 'A' and j == i-lag}
        conclusion = answer == ('ordered' if edges else 'any') if answer in ('ordered', 'any') else None
        if not isinstance(basis, dict) or basis.get('read') not in ('A', 'B'):
            return conclusion, None
        witness = basis.get('edge')
        if not isinstance(witness, list) or len(witness) not in (0, 2) or not all(type(i) is int for i in witness):
            return conclusion, None
        support = tuple(witness) in edges if edges else witness == []
        return conclusion, basis['read'] == read and support
    values = task['values']; n = len(values)
    mean = Fraction(sum(values), n)
    sse = sum((x-mean)**2 for x in values)
    den = n if task['purpose'] == 'population' else n-1
    conclusion = compare_number(answer, sse/den)
    if not isinstance(basis, dict):
        return conclusion, None
    s, d = number(basis.get('sse')), number(basis.get('den'))
    return conclusion, None if s is None or d is None else (s == sse and d == den)


@dataclass
class State:
    # 每段历史只对应一人、一门课、一个目标。变式标识由题目配置给出。
    seen: set = field(default_factory=set)
    witnesses: set = field(default_factory=set)


@dataclass(frozen=True)
class Decision:
    action: str
    next_activity: str
    reason: str


def route(course, variant, conclusion, basis, hint, state):
    if variant not in TASKS[course] or hint not in range(4):
        raise ValueError('unknown variant or hint level')
    fresh = variant not in state.seen
    state.seen.add(variant)
    fix_basis, fix_answer, successor = TARGETS[course]
    if conclusion is False or basis is False:
        state.witnesses.clear()
        return Decision('remediate', fix_basis if basis is False else fix_answer, 'counterevidence')
    if conclusion is None or basis is None:
        return Decision('probe', variant, 'missing-conclusion' if conclusion is None else 'missing-basis')
    if hint == 0 and fresh:
        state.witnesses.add(variant)
        if len(state.witnesses) >= 2:
            return Decision('advance', successor, 'two-independent-variants')
    unused = next((v for v in TASKS[course] if v not in state.seen), None)
    if unused is None:
        return Decision('review', 'teacher-review', 'no-unseen-variant')
    why = 'assisted' if hint else ('new-independent-witness' if fresh else 'repeat')
    return Decision('transfer', unused, why)


# 独立于 grade 的字面作答槽位（不通过取参考答案的程序动态制造正确输入）。
RESPONSES = {
    'loop': {
        'A': ('ordered', 'any', {'read':'A','edge':[1,2]}, {'read':'B','edge':[]}),
        'B': ('any', 'ordered', {'read':'B','edge':[]}, {'read':'A','edge':[1,2]}),
        'C': ('ordered', 'any', {'read':'A','edge':[3,5]}, {'read':'A','edge':[3,4]}),
    },
    'variance': {
        'A': ('8/3', '4', {'sse':'8','den':3}, {'sse':'8','den':2}),
        'B': ('4', '8/3', {'sse':'8','den':2}, {'sse':'8','den':3}),
        'C': ('20/3', '5', {'sse':'20','den':3}, {'sse':'20','den':4}),
    },
}
# 每个时间点是（变式号、作答类型、已用提示级数）。最后一列是协议期望，
# 单独用于校验。route 不接收历史模板名、作答类型或预期动作。
HISTORIES = (
    ('未答', [('A','blank',0)], 'probe'),
    ('只有结论', [('A','no-basis',0)], 'probe'),
    ('结论对而依据错', [('A','bad-basis',0)], 'remediate'),
    ('结论错而依据对', [('A','bad-answer',0)], 'remediate'),
    ('提示后完成', [('A','complete',2)], 'transfer'),
    ('原题重做', [('A','complete',0),('A','complete',0)], 'transfer'),
    ('两道独立变式', [('A','complete',0),('B','complete',0)], 'advance'),
    ('提示后两道独立变式', [('A','complete',1),('B','complete',0),('C','complete',0)], 'advance'),
    ('提示后重做再换题', [('A','complete',1),('A','complete',0),('B','complete',0)], 'transfer'),
    ('出现反证后改正一道', [('A','complete',0),('B','bad-answer',0),('C','complete',0)], 'review'),
)


def run():
    records = []
    policies = ('conclusion_only', 'current_turn', 'evidence_history')
    summary = {k: Counter() for k in policies}
    for course in TASKS:
        for label, inputs, expected in HISTORIES:
            state = State(); trace = []
            for v, mode, h in inputs:
                a, wrong_a, b, wrong_b = RESPONSES[course][v]
                answer = None if mode == 'blank' else (wrong_a if mode == 'bad-answer' else a)
                basis = None if mode in ('blank', 'no-basis') else (wrong_b if mode == 'bad-basis' else b)
                c, r = grade(course, v, answer, basis)
                result = route(course, v, c, r, h, state)
                advance = dict(zip(policies,(c is True, c is True and r is True and h == 0,
                                             result.action == 'advance')))
                trace.append(dict(variant=v, answer=answer, basis=basis, hint=h, c=c, b=r,
                                  decision=asdict(result), seen=sorted(state.seen), witnesses=sorted(state.witnesses),
                                  advance=advance))
            assert trace[-1]['decision']['action'] == expected, (course, label, trace)
            eligible = expected == 'advance'
            for policy, proposed in trace[-1]['advance'].items():
                s = summary[policy]; s['eligible' if eligible else 'ineligible'] += 1
                s['true_advance' if eligible else 'premature'] += int(proposed)
            records.append(dict(course=course, history=label, expected_terminal=expected, turns=trace))
    return dict(unit='constructed history terminal, not a student', threshold=2, courses=TASKS,
                summary=summary, histories=records)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(); g.add_argument('--save',action='store_true'); g.add_argument('--check',action='store_true')
    args = ap.parse_args(); data = run()
    if args.save: OUTPUT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if args.check and json.loads(OUTPUT.read_text(encoding='utf8')) != data: raise SystemExit('记录与本次回放不同')
    print(json.dumps(data['summary'],ensure_ascii=False,indent=2))
