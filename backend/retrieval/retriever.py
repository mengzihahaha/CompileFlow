import math
import re
from collections import Counter
from typing import Any

import jieba


# 专业术语词典：避免 jieba 把关键术语切碎，也让数学/计算机单字术语得以成词。
_DOMAIN_TERMS = (
    # 随机过程（用户导入的课件）
    "随机过程", "马尔可夫链", "泊松过程", "布朗运动", "鞅", "平稳分布",
    "转移概率", "到达间隔", "独立增量", "平稳增量", "数字特征", "协方差",
    "相关函数", "状态空间", "吸收态", "常返", "遍历", "平稳分布",
    # 编译原理
    "词法分析", "词法分析器", "语法分析", "语义分析", "抽象语法树", "语法树",
    "数据依赖", "数据冒险", "控制冒险", "结构冒险", "循环携带依赖", "依赖距离",
    "最长匹配", "正则表达式", "自动机", "符号表", "中间代码", "目标代码",
    "字符流", "词素", "作用域", "类型检查",
    # RISC-V 与流水线
    "流水线", "转发", "旁路", "指令重排", "分支预测", "立即数", "函数调用",
    "栈指针", "寄存器", "向量长度无关", "掩码执行", "符号扩展", "零扩展",
)

for _term in _DOMAIN_TERMS:
    jieba.add_word(_term)

# 中英文停用词：过滤虚词、助词与常见无实义词，降低检索噪声。
_STOPWORDS = frozenset({
    # 中文单字虚词/量词
    "的", "了", "是", "在", "和", "与", "或", "及", "对", "把", "被", "从",
    "为", "以", "这", "那", "之", "其", "也", "都", "就", "但", "而", "并",
    "于", "向", "由", "等", "个", "们", "你", "我", "他", "她", "它", "如",
    "若", "则", "即", "且", "故", "因", "要", "会", "能", "可", "应", "需",
    "得", "做", "用", "有", "无", "没", "不", "很", "最", "更", "又", "再",
    "才", "刚", "正", "将", "已", "曾", "过", "着", "呢", "吗", "吧", "啊",
    "呀", "哦", "哪", "什么", "怎么", "如何", "为什么", "哪些",
    # 中文多字虚词
    "可以", "能够", "应该", "需要", "通过", "进行", "对于", "关于", "根据",
    "按照", "表示", "成为", "作为", "以及", "因为", "所以", "如果", "但是",
    "然而", "并且", "或者", "一个", "一些", "这个", "那个", "这些", "那些",
    "其中", "以下", "以上", "例如", "比如", "我们", "你们", "它们",
    # 英文停用词
    "the", "a", "an", "of", "to", "in", "for", "and", "or", "is", "are",
    "was", "were", "be", "been", "being", "this", "that", "these", "those",
    "it", "its", "as", "at", "by", "on", "from", "with", "we", "you", "they",
    "he", "she", "i", "do", "does", "did", "have", "has", "had", "will",
    "would", "can", "could", "should", "not", "no", "but", "if", "then",
    "than", "so", "such", "into", "over", "under", "about", "between",
})

_CJK = re.compile(r"[\u3400-\u9fff]+")
_ASCII_TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]*|\d+(?:\.\d+)?")


def tokenize(text: str) -> list[str]:
    """Tokenize text into index terms.

    Non-Chinese segments (words, numbers, identifiers like ``vsetvli``, ``RAW``)
    keep the original ASCII tokenization. Chinese segments are segmented with
    jieba, then filtered through a stopword list.
    """
    terms: list[str] = []
    lowered = text.lower()
    pos = 0
    for match in _CJK.finditer(lowered):
        terms.extend(tok for tok in _ASCII_TOKEN.findall(lowered[pos:match.start()]) if tok not in _STOPWORDS)
        for word in jieba.cut(match.group(0)):
            if word in _STOPWORDS:
                continue
            terms.append(word)
        pos = match.end()
    terms.extend(tok for tok in _ASCII_TOKEN.findall(lowered[pos:]) if tok not in _STOPWORDS)
    return terms


def score_texts(query: str, texts: list[str]) -> list[float]:
    """Score each text against a query, returning one BM25-lite score per text.

    Used for retrieval over attachment pages, where the "chunks" are the pages
    of an uploaded material rather than corpus chunks.
    """
    query_terms = tokenize(query)
    if not query_terms or not texts:
        return [0.0] * len(texts)
    term_freqs = [Counter(tokenize(text)) for text in texts]
    total_terms = sum(sum(freq.values()) for freq in term_freqs)
    average_length = total_terms / len(term_freqs)
    document_frequency: Counter = Counter()
    for freq in term_freqs:
        for term in freq:
            document_frequency[term] += 1
    return [
        score_chunk(query_terms, freq, sum(freq.values()), average_length, document_frequency, len(texts))
        for freq in term_freqs
    ]


def build_index(chunks: list[Any]) -> tuple[dict[str, Counter], float, Counter]:
    """Precompute per-chunk term frequencies, average length and document frequency.

    The locator (title path) is tokenized twice so heading terms carry more
    weight than body terms. document_frequency counts how many chunks contain
    each term, matching the original scoring implementation exactly.
    """
    chunk_terms = {
        chunk.id: Counter(tokenize(chunk.text + " " + chunk.locator + " " + chunk.locator))
        for chunk in chunks
    }
    total_terms = sum(sum(terms.values()) for terms in chunk_terms.values())
    average_length = total_terms / len(chunk_terms) if chunk_terms else 0.0
    document_frequency: Counter = Counter()
    for terms in chunk_terms.values():
        for term in terms:
            document_frequency[term] += 1
    return chunk_terms, average_length, document_frequency


def score_chunk(
    query_terms: list[str],
    frequencies: Counter,
    length: int,
    average_length: float,
    document_frequency: Counter,
    total_chunks: int,
) -> float:
    score = 0.0
    for term in set(query_terms):
        frequency = frequencies.get(term, 0)
        if not frequency:
            continue
        df = document_frequency[term]
        inverse_frequency = math.log(1 + (total_chunks - df + 0.5) / (df + 0.5))
        denominator = frequency + 1.2 * (0.25 + 0.75 * length / average_length)
        score += inverse_frequency * frequency * 2.2 / denominator
    return score
