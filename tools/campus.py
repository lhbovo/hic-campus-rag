"""精编库的离线检查、格式转换和中文 BM25 检索。运行仅依赖标准库。"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
B = DATA / 'benchmark/processed_data/hic'
M = DATA / 'benchmark/metadata'
ALT = DATA / 'meta_chunking'


def load(path):
    s = path.read_text(encoding='utf-8')
    return [json.loads(row) for row in s.splitlines()] if path.suffix == '.jsonl' else json.loads(s)


docs = load(B/'corpus.jsonl')
locations = load(M/'locations.jsonl')
sources = load(M/'sources.json')
queries = load(B/'hic_queries.json')['input_data']
qrels = load(M/'qrels.json')
dialogue = load(M/'dialogue.jsonl')
index = {d['doc_id']: d['text'] for d in docs}
refs = {d['doc_id']: d for d in locations}


def convert():
    # context 使用同一资料中相邻片段作为干扰项。不能将这个含答案的文件用作检索库。
    keys = list(index)
    result = []
    for q in queries:
        qid = q['query_id']
        selected = []
        for gold in qrels[qid]:
            pos = keys.index(gold)
            for k in keys[max(0, pos-2):pos+3]:
                if refs[k]['source_id'] == refs[gold]['source_id'] and k not in selected:
                    selected.append(k)
        context = '\n'.join(f'[{k}] {index[k]}' for k in selected)
        result.append(dict(input=q['query'], context=context, answers=[q['gt_answer']],
                           length=len(context), dataset='hic', language='zh',
                           all_classes=None, _id=qid))
    return result


def export():
    ALT.mkdir(exist_ok=True)
    (ALT/'chunks.json').write_text(json.dumps(list(index.values()),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (ALT/'hic_qa.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in convert()),encoding='utf8')


def check():
    assert len(index)==len(docs)==len(refs)==len(locations)==len(set(index.values()))
    assert index.keys()==refs.keys()
    assert {r['source_id'] for r in locations}=={s for s,v in sources.items() if v['scope']=='campus'}
    assert all(r['page_or_sheet']>=1 and r['section'] for r in locations)
    assert len(qrels)==len(queries) and set(qrels)=={q['query_id'] for q in queries}
    assert all(q['gt_answer'] and q['query'] for q in queries)
    assert all(v and len(v)==len(set(v)) and set(v)<=index.keys() for v in qrels.values())
    assert len({q['query'] for q in queries+dialogue})==len(queries)+len(dialogue)
    assert len({q['query_id'] for q in queries+dialogue})==len(queries)+len(dialogue)
    assert {q['expected_action'] for q in dialogue}=={'clarify','abstain'}
    assert load(ALT/'chunks.json')==list(index.values())
    assert load(ALT/'hic_qa.jsonl')==convert()
    # 阻止常见联系方式、学号、损坏字符和本地绝对路径进入发布数据。
    for path in DATA.rglob('*.json*'):
        s = path.read_text(encoding='utf8')
        assert not re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)|\d{12}[Nn]|[\w.+-]+@[\w.-]+|�|[CE]:\\',s),path
    print('PASS',len(docs),'chunks,',len(queries),'QA,',len(dialogue),'dialogue,',
          len({r['topic'] for r in locations}),'topics')


def terms(text):
    # 中文按单字、相邻双字切分。保留连贯数字、小数和英文缩写。
    for group in re.findall(r'[一-龥]+|\d+(?:\.\d+)?|[a-z]+',text.lower()):
        if '\u4e00' <= group[0] <= '\u9fa5':
            yield from group
            yield from (group[i:i+2] for i in range(len(group)-1))
        else:
            yield group


tf = {k:Counter(terms(t)) for k,t in index.items()}
df = Counter(w for row in tf.values() for w in row)
avg = sum(c.total() for c in tf.values())/len(tf)


def search(q, top=5):
    words = sorted(set(terms(q)))
    def score(k):
        row = tf[k]
        norm = 1.2*(0.25+0.75*row.total()/avg)
        return sum(math.log(1+(len(tf)-df[w]+0.5)/(df[w]+0.5))*2.2*row[w]/(row[w]+norm)
                   for w in words if w in row)
    scored = [(key,score(key)) for key in index]
    return [key for key,s in sorted(scored,key=lambda x:-x[1]) if s>0][:top]


def bench():
    for k in (1,3,5):
        counts = []
        for q in queries:
            gold = set(qrels[q['query_id']])
            hits = gold.intersection(search(q['query'],k))
            counts.append(len(hits)/len(gold))
        print(f'k={k}  Hit@k={sum(x>0 for x in counts)/len(counts):.2%}  '
              f'Recall@k={sum(counts)/len(counts):.2%}  AllEvidence@k={counts.count(1)/len(counts):.2%}')


if __name__ == '__main__':
    action = sys.argv[1] if len(sys.argv)>1 else 'check'
    if action=='export':
        export()
        check()
    elif action=='check':
        check()
    elif action=='bench':
        check()
        bench()
    elif action=='search' and len(sys.argv)>2:
        for key in search(' '.join(sys.argv[2:])):
            loc = refs[key]
            print(key,index[key],'\n ',sources[loc['source_id']]['file'],loc['page_or_sheet'],loc['section'])
    else:
        raise SystemExit('使用 check、export、bench 或 search "问题"')
