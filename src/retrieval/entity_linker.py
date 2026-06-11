import re

from src.extraction.entity_normalizer import normalize_entity
from src.utils.llm_client import chat, extract_json


QUERY_ENTITY_PROMPT = """你是《红楼梦》问答系统的实体识别器。从用户问题中提取所有被提及或隐含的人物、地点、机构、物件、概念实体。

用户问题：
{question}

输出 JSON 字符串数组，每项为问题中出现的实体名称（保留原文称呼，如"宝二爷""林妹妹"）。若无相关实体则输出 []。
仅输出 JSON，不要解释。"""


def link_query_entities(question, entities, alias_map, top_k=5):
    """Link entities in a question to canonical entities using LLM NER."""
    found = _link_query_entities_llm(question, alias_map)
    if not found:
        found = _link_query_entities_fallback(question, entities, alias_map)
    if top_k:
        return found[:top_k]
    return found


def _link_query_entities_llm(question, alias_map):
    prompt = QUERY_ENTITY_PROMPT.format(question=question)
    try:
        raw = chat(
            [{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=512,
        )
        parsed = extract_json(raw)
    except Exception:
        return []

    names = _parse_entity_names(parsed)
    found = []
    seen = set()
    for name in names:
        canonical = normalize_entity(name, alias_map)
        if not canonical or len(canonical) < 2 or canonical in seen:
            continue
        seen.add(canonical)
        found.append(canonical)
    return found


def _parse_entity_names(parsed):
    if parsed is None:
        return []
    if isinstance(parsed, list):
        names = []
        for item in parsed:
            if isinstance(item, str):
                names.append(item.strip())
            elif isinstance(item, dict):
                for key in ("canonical_name", "name", "entity", "mention"):
                    if item.get(key):
                        names.append(str(item[key]).strip())
                        break
        return names
    if isinstance(parsed, dict):
        for key in ("entities", "entity_names", "names"):
            if isinstance(parsed.get(key), list):
                return _parse_entity_names(parsed[key])
    return []


def _link_query_entities_fallback(question, entities, alias_map):
    """Rule-based fallback when LLM NER fails or returns nothing."""
    found = set()

    for alias, canonical in alias_map.items():
        if len(alias) >= 2 and alias in question:
            found.add(canonical)

    for e in entities:
        name = e["canonical_name"]
        if len(name) >= 2 and name in question:
            found.add(name)

    stop_chars = set("的了么呢吗吧啊是有什么怎这不那请直接回答时可道能会去来着过到说就和也很都才又在比而")
    ngrams = set()
    for n in (3, 2):
        for i in range(len(question) - n + 1):
            seg = question[i:i + n]
            if re.fullmatch(r"[\u4e00-\u9fff]{%d}" % n, seg):
                if not any(c in stop_chars for c in seg):
                    ngrams.add(seg)

    for name in sorted(ngrams, key=lambda x: -len(x)):
        if not any(name in other and name != other for other in ngrams):
            found.add(name)

    return list(found)
