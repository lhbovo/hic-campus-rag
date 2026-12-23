# 中传海南校园数字人问答语料库

面向中国传媒大学海南国际学院校园数字人项目。精编库含 **31 份来源、15 个主题、133 条知识片段**。另有 130 道有参考答案的问题及 20 个追问或拒答场景。数据由 AI 辅助从归档资料中选取、改写和标注，未经校方审核。用于课程实验，实际办理以对应学年、专业和考次的正式通知为准。

## 先试一个问题

Python 3.10 及以上即可运行精编库，已在 Python 3.12.14 测试。无需联网、API 密钥或安装依赖。在仓库根目录运行：

```bash
python tools/campus.py search "体育免修还要选课吗"
python tools/campus.py check
python tools/campus.py bench
```

首条命中为 `S28-012`。依据 2025 年《本科生选课管理办法》第十六条第一项，因身体原因申请体育免修需要先选体育课，再办理免修。原件位置为 PDF 第 5 页。数字人可以播报结论，在画面上同步显示文件、页码和条款。

## 数据入口

| 文件 | 用途 |
| --- | --- |
| [corpus.jsonl](data/benchmark/processed_data/hic/corpus.jsonl) | 只将这个精编文件送入检索器。每行一个 doc_id 和 text |
| [hic_queries.json](data/benchmark/processed_data/hic/hic_queries.json) | input_data 内含 query_id、query、gt_answer。120 道单片段题和 10 道双片段题 |
| [qrels.json](data/benchmark/metadata/qrels.json) | 问题编号映射到所需证据编号列表，双片段题需要两条证据 |
| [locations.jsonl](data/benchmark/metadata/locations.jsonl) | 从 doc_id 查 source_id、主题、版本范围、页码及条款 |
| [sources.json](data/benchmark/metadata/sources.json) | 原文件名、SHA-256、归档来源链接和处理范围。含 7 本仅本地处理的教材条目 |
| [dialogue.jsonl](data/benchmark/metadata/dialogue.jsonl) | 10 道信息不足需追问，10 道无依据、实时或隐私问题需拒答或说明限制。单独评估 |
| [chunks.json](data/meta_chunking/chunks.json) | 133 条片段组成的字符串数组，顺序与语料文件一致 |
| [hic_qa.jsonl](data/meta_chunking/hic_qa.jsonl) | 含问题、参考答案、相邻片段上下文的阅读理解样本。length 按 Unicode 字符数计 |

**严防答案泄漏。** 题库、出处映射、对话样本及含答案的阅读理解文件均不参加检索。用检索器返回的真实片段和模型实际回答组装后续 RAGChecker 评测输入。此处未模拟生成模型输出。双片段示例 [HIC-Q124](data/benchmark/metadata/qrels.json) 比较学院旧批次与校级新办法，不能合并成一条通用公式。

### 来源与清洗

- 原目录共 44 个文件。两份目录只用于核实来源，三份含学生劳动、志愿或活动记录的表格排除，一份同内容拍照手册按哈希去重。外部链接目录不当作正文。
- 31 份校园与考试资料中包括 25 份文档、网页或表格，以及 6 张图片。按完整规则、操作步骤或表格行编写片段。图片只录入核对过的字段，雅思考期仅为节选。GPA 表覆盖 60 至 100 分的全部 81 个半分档，不能代替特定推免办法。家具表不采用单位明显异常的字段。
- PDF 页码按文件页面顺序从 1 开始计，可能与印刷页码不同。XLSX 的数字为工作表序号，其余文件用 1 加文字位置定位。HTML 整理页的链接指向归档中登记的相关资料。教材链接为空时以本地文件名和指纹核实。
- 学生经验帖、历史通知、学校规章及考试指南应分别使用。海南国际学院 2026 推免细则发布于 2025 年，校级 2026 试行办法属于另一份文件。老版学生手册不能覆盖后续修订。全国雅思考期不代表海口实时考位。
- 语料为课程研究样本，不能查询个人课表、成绩、审批或实时状态。引用材料权利归原作者或发布机构所有，仓库未附原始文档或外部数据集。

## 可复现检索基线

仅用精编语料，按中文字及相邻双字、英文单词和数字切词，使用 BM25（k1=1.2，b=0.75）。全部 130 道有答案的题参与检索自测。题目和片段同源，未使用独立盲测集，不能据此推断真实用户问答准确率。

| 前 k 条 | 至少命中一条证据 | 逐题证据召回率均值 | 找齐全部证据 |
| ---: | ---: | ---: | ---: |
| 1 | 83.85% | 80.00% | 76.15% |
| 3 | 96.15% | 95.00% | 93.85% |
| 5 | 98.46% | 97.69% | 96.92% |

前 5 条找齐 126/130。Q010 代选课和 Q108 成绩有效期未命中指定证据。Q123 选课核对和 Q130 采集照片仅找到部分证据。下一步适合加入独立收集的口语提问，比较字词检索与向量混合检索。

## 扩展与复建

修改精编片段或题目后，保持来源、页码和证据编号同步，运行 `python tools/campus.py export` 重新生成两份 Meta-Chunking 风格文件，随后执行检查和基线测试。检查覆盖编号唯一性、非空答案、来源与证据引用、导出一致性和常见个人信息模式，不能代替人工复核。

持有相同原件目录时，可另外生成本地扩展库。请在独立 Python 3.12 虚拟环境内运行，最后一个参数是原件文件夹路径。

```bash
python -m pip install -r requirements.txt
python tools/extract_local.py "../中传海南2026一站通原件"
```

脚本只接受清单内指纹匹配的文档，使用 PDF 文字层、Word 正文与表格、HTML 可见文本及家具工作表。逐页清理并优先沿句末分块，去掉过短页及相同片段。当前样本得到 `local/campus/` 1,359 条及 `local/textbooks/` 10,622 条，各有 corpus.jsonl 与 locations.jsonl。图片由精编库单独覆盖。两类本地数据各自建索引，编号与精编库分开。精编题目的 qrels 只适用于精编库。

本地扩展库含历史资料、英文教材和自动提取的原文，可能存在姓名、断句、公式缺字和表格错列。只作本地候选材料，未经复核请勿对外发布。原件、扩展库及虚拟环境均不纳入 Git。

## 参考格式

- [RAGChecker benchmark](https://github.com/amazon-science/RAGChecker/tree/main/data/benchmark) 的 [LoTTE 处理脚本](https://github.com/amazon-science/RAGChecker/blob/main/data/benchmark/process_lotte.py) 提供语料、问题与答案的字段约定。
- [Meta-Chunking](https://github.com/IAAR-Shanghai/Meta-Chunking) 及 [Google Drive 数据包](https://drive.google.com/file/d/1nUPV6hSOZHhlakmlDFPpdBCmLjI5tB_a/view) 中的 multifieldqa_zh 原始记录和分块结果提供阅读理解与字符串数组格式。本库使用规则和语义单元整理，未运行论文的模型分块算法。
