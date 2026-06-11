import json
import re
from collections.abc import Mapping

from src.utils.llm_client import chat, extract_json
from src.extraction.prompts import ANSWER_PROMPT


def generate_answer(question, episodic_context, semantic_context, raw_context=None, model=None):
    epi_text = _format_context(episodic_context)
    sem_text = _format_context(semantic_context)
    raw_text = _format_raw_context(raw_context or [])

    prompt = ANSWER_PROMPT.format(
        question=question,
        episodic_context=epi_text or "无",
        semantic_context=sem_text or "无",
        raw_context=raw_text or "无",
    )
    resp = chat(
        [{"role": "user", "content": prompt}],
        model=model,
        max_tokens=2048,
        response_format={"type": "json_object"},
    )
    result = extract_json(resp)
    if result is None:
        result = _fallback_result_from_text(resp) or {
            "answer": _repair_mojibake(resp),
            "citations": [],
            "used_memory": ["episodic", "semantic"],
        }
    else:
        result = _repair_text_values(result)
    result["citations"] = _filter_citations(
        result.get("citations", []),
        episodic_context + semantic_context + (raw_context or []),
    )
    return result


def _fallback_result_from_text(text):
    answer = _extract_json_string_field(text, "answer")
    if answer is None:
        return None
    return {
        "answer": _repair_mojibake(answer),
        "citations": [],
        "used_memory": ["episodic", "semantic", "raw"],
    }


def _extract_json_string_field(text, field):
    pattern = r'"{}"\s*:\s*"((?:\\.|[^"\\])*)"'.format(re.escape(field))
    match = re.search(pattern, text)
    if not match:
        return None
    try:
        return json.loads('"' + match.group(1) + '"')
    except json.JSONDecodeError:
        return match.group(1)


def _repair_text_values(value):
    if isinstance(value, str):
        return _repair_mojibake(value)
    if isinstance(value, list):
        return [_repair_text_values(item) for item in value]
    if isinstance(value, Mapping):
        return {key: _repair_text_values(item) for key, item in value.items()}
    return value


def _repair_mojibake(text):
    """Repair common text encoding artifacts from model/provider responses."""
    if not isinstance(text, str) or not text:
        return text

    best = _repair_literal_unicode_escapes(text)
    best_score = _mojibake_score(text)
    for encoding in ("latin1", "cp1252"):
        try:
            candidate = _repair_literal_unicode_escapes(text.encode(encoding).decode("utf-8"))
        except UnicodeError:
            continue
        score = _mojibake_score(candidate)
        if score < best_score:
            best = candidate
            best_score = score
    return best


def _repair_literal_unicode_escapes(text):
    if not re.search(r"\\u[0-9a-fA-F]{4}", text):
        return text

    candidate = re.sub(
        r"\\u([0-9a-fA-F]{4})",
        lambda match: chr(int(match.group(1), 16)),
        text,
    )

    if _cjk_count(candidate) > _cjk_count(text):
        return candidate
    return text


def _mojibake_score(text):
    suspicious = sum(1 for ch in text if ch in "ÃÂâåæçèéêäöüï½¾¼‰")
    replacements = text.count("\ufffd")
    cjk = _cjk_count(text)
    return suspicious * 4 + replacements * 8 - cjk


def _cjk_count(text):
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def _format_context(contexts):
    if not contexts:
        return "无"
    lines = []
    for i, ctx in enumerate(contexts):
        mem_type = ctx.get("memory_type", "")
        if mem_type == "episodic":
            lines.append(
                f"- [E{i}] unit={ctx.get('unit_id','')} ref={ctx.get('source_ref','')} "
                f"score={ctx.get('score',0):.3f}\n"
                f"  text: {_clip(ctx.get('text', ''), 600)}"
            )
        else:
            evidence = _join_value(ctx.get("evidence", ""))
            refs = "、".join(_extract_refs(ctx.get("source_refs", "")))
            lines.append(
                f"- [S{i}] {ctx.get('subject','')} --{ctx.get('predicate','')}--> "
                f"{ctx.get('object','')}: ref={refs} "
                f"score={ctx.get('score',0):.3f}\n"
                f"  evidence: {_clip(evidence, 700)}"
            )
    return "\n".join(lines)


def _format_raw_context(contexts):
    if not contexts:
        return "无"
    lines = []
    for i, ctx in enumerate(contexts[:8]):
        lines.append(
            f"- [R{i}] ref={ctx.get('source_ref','')} "
            f"ch={ctx.get('chapter_id','')} score={ctx.get('score',0):.3f} "
            f"method={ctx.get('retrieval_method','')}\n"
            f"  text: {_clip(ctx.get('text', ''), 600)}"
        )
    return "\n".join(lines)


def _clip(text, limit):
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


def _filter_citations(citations, contexts):
    allowed = set()
    for ctx in contexts:
        if ctx.get("memory_type") in ("episodic", "raw"):
            ref = ctx.get("source_ref", "")
            if ref:
                allowed.add(str(ref))
        else:
            allowed.update(_extract_refs(ctx.get("source_refs", "")))

    filtered = []
    for citation in citations or []:
        ref = str(citation.get("source_ref", ""))
        if ref in allowed:
            filtered.append(citation)
    return filtered


def _extract_refs(value):
    if not value:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    if not isinstance(value, str):
        return [str(value)]

    text = value.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return [text]
    if isinstance(parsed, list):
        return [str(v) for v in parsed if v]
    if parsed:
        return [str(parsed)]
    return []


def _join_value(value):
    if isinstance(value, list):
        return "；".join(str(v) for v in value if v)
    if not isinstance(value, str):
        return str(value or "")

    text = value.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return value
    if isinstance(parsed, list):
        return "；".join(str(v) for v in parsed if v)
    return str(parsed)
