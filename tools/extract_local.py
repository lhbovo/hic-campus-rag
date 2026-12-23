"""只处理清单中内容指纹一致的原件。抽取结果在本地生成，禁止自动推送。"""
from pathlib import Path
import json, hashlib, re, sys
import pypdfium2 as pdf
from docx import Document
from openpyxl import load_workbook
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/benchmark/metadata/sources.json'


def pages(path):
    if path.suffix == '.pdf':
        with pdf.PdfDocument(path) as doc:
            for page in doc:
                textpage = page.get_textpage()
                yield textpage.get_text_range()
                textpage.close()
                page.close()
    elif path.suffix == '.docx':
        doc = Document(path)
        yield '\n'.join([p.text for p in doc.paragraphs] +
                        [' '.join(dict.fromkeys(c.text for c in row.cells))
                         for table in doc.tables for row in table.rows])
    elif path.suffix == '.xlsx':
        book = load_workbook(path, data_only=True, read_only=True)
        for sheet in book:
            yield sheet.title + '\n' + '\n'.join(
                ' '.join(str(c) for c in row if c and 'DISPIMG' not in str(c)) for row in sheet.values)
        book.close()
    elif path.suffix == '.html':
        tree = html.fromstring(path.read_text(encoding='utf-8-sig'))
        for node in tree.xpath('//script|//head|//style'):
            node.drop_tree()
        yield '\n'.join(tree.itertext())


def clean(text, english):
    text = re.sub(r'[\u0000-\u0008\u000b-\u001f\ue000-\uf8ff]', '', text)
    text = re.sub(r'(?m)^\s*[-—]\s*\d+\s*[-—]\s*$', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    if not english:
        text = re.sub(r'(?<=[一-龥]) +(?=[一-龥])', '', text)
        text = re.sub(r'[\w.+-]+@[\w.-]+|(?<!\d)(?:1[3-9]\d{9}|0\d{2,3}[- ]?\d{7,8}|\d{10,}[A-Za-z]?)(?!\d)', '〔已隐去〕', text)
        text = re.sub(r'(?:(?:副?组长|组员|成员)[：:])[^。]{1,120}。', '〔名单略〕。', text)
    return text


def split(text, limit):
    # 优先按句末、分号和单词边界切开，避免将大段表格串成一条记录。
    while len(text) > limit:
        cut = max(text.rfind(x, limit//2, limit) for x in ('。', '；', '！', '？', '. ', '? ', '! '))
        if cut < 0:
            cut = max(text.rfind(x, limit//2, limit) for x in ('，', '、', ' '))
        cut = cut + 1 if cut >= 0 else limit
        yield text[:cut].strip()
        text = text[cut:].strip()
    if text:
        yield text


def run(src, out):
    sources = json.loads(SOURCE.read_text(encoding='utf8'))
    for name, english in [('campus', False), ('textbooks', True)]:
        folder = out / name
        folder.mkdir(parents=True, exist_ok=True)
        seen = set()
        count = 0
        with (folder/'corpus.jsonl').open('w', encoding='utf8') as corpus, (folder/'locations.jsonl').open('w', encoding='utf8') as loc:
            for sid, entry in sources.items():
                if (entry['scope']=='local_textbook') != english or entry['type']=='image_selection':
                    continue
                path = src / entry['file']
                if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                    raise ValueError(f'{sid} 内容已更新，请重新核验原件')
                for number, raw in enumerate(pages(path), 1):
                    text = clean(raw.replace('#�', ''), english)
                    if len(text) < 25:
                        continue
                    for i, chunk in enumerate(split(text, 1350 if english else 360), 1):
                        if len(chunk) < 12 or chunk in seen:
                            continue
                        seen.add(chunk)
                        key = f'{sid}-{number:04}-{i:02}'
                        print(json.dumps(dict(doc_id=key,text=chunk),ensure_ascii=False),file=corpus)
                        print(json.dumps(dict(doc_id=key,source_id=sid,page_or_sheet=number,file=path.name),ensure_ascii=False),file=loc)
                        count += 1
        print(name, count, flush=True)


if __name__ == '__main__':
    run(Path(sys.argv[1]), ROOT / 'local')
