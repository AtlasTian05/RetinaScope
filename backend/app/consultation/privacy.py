"""Best-effort identifier filtering; free-text consent remains mandatory."""

import re


def redact(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[邮箱已移除]", text)
    text = re.sub(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)", "[电话已移除]", text)
    text = re.sub(r"(?<!\d)\d{17}[\dXx](?!\d)", "[证件已移除]", text)
    return re.sub(
        r"(?:姓名|患者编号|病历号|身份证|住址|联系电话)\s*[:：]\s*[^\s，,；;。\n]+",
        "[身份信息已移除]",
        text,
    )


URGENT_TERMS = (
    "突然视力下降",
    "突发视力下降",
    "突然失明",
    "突发失明",
    "幕布遮挡",
    "眼外伤",
    "化学品入眼",
    "突发视野缺损",
)
CLAUSES = r"[，,。；;\n]|但是|然而|不过|但"
NEGATIVE_OR_HYPOTHETICAL = (
    r"(没有|未见|否认|无|不伴|未出现|未发生|不曾|如果|假如|是否|担心|预防|避免).{0,6}$"
)


def affirmed_terms(text: str, terms) -> list[str]:
    hits = []
    for clause in re.split(CLAUSES, text):
        for term in terms:
            for match in re.finditer(re.escape(term), clause):
                prefix = clause[max(0, match.start() - 10) : match.start()]
                if not re.search(NEGATIVE_OR_HYPOTHETICAL, prefix):
                    hits.append(term)
    return list(dict.fromkeys(hits))


def urgent_symptoms(text: str) -> list[str]:
    return affirmed_terms(text, URGENT_TERMS)


def retrieval_query(question, symptoms, history, findings, labels, names, *, chat_history=()):
    from utils.rag import RED_FLAG_TERMS

    clauses = re.split(CLAUSES, f"{question}，{symptoms}，{history}，{findings}")
    clean = []
    for clause in clauses:
        for term in RED_FLAG_TERMS | set(URGENT_TERMS):
            if term in clause and term not in affirmed_terms(clause, [term]):
                clause = clause.replace(term, "")
        clean.append(clause)
    # Carry only recognized disease names, never arbitrary prior instructions,
    # identifiers, assistant output or historic emergency symptoms. An explicit
    # current topic supersedes the old one; only the last three user turns count.
    topics = [name for code, name in names.items() if code not in {"N", "O"} and len(name) >= 3]
    current = " ".join(clean)
    carried = []
    if not any(topic in current for topic in topics):
        users = [m for m in chat_history[-12:] if m.get("role") == "user"][-3:]
        for item in reversed(users):
            text = redact(str(item.get("content", ""))[:1000])
            carried = [topic for topic in topics if topic in text]
            if carried:
                break
    return redact(" ".join(clean + carried + [names.get(label, label) for label in labels]))[:4000]
