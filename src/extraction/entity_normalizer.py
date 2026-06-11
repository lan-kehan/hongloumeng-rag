"""Dynamic entity extraction and normalization for HongLouMeng."""
import re
from src.utils.llm_client import chat, extract_json


ENTITY_EXTRACTION_PROMPT = """你是《红楼梦》实体识别器。请从以下文本中提取所有有意义的人物、地点、机构、物件和概念实体。

对每个实体，提供：
- canonical_name: 规范名称
- aliases: 该实体在文本中出现的所有别称
- entity_type: person/place/object/group/concept
- description: 简短描述

重点识别人物，包括所有出场角色（丫鬟、仆从、次要角色等），不要遗漏。

输出 JSON 数组：
[
  {{"canonical_name": "...", "aliases": ["..."], "entity_type": "person/place/object/group/concept", "description": "..."}}
]

文本：
{text}

输出 JSON："""


def extract_entities_from_text(text: str, chunk_size=4000):
    """Extract entities from text in chunks using LLM."""
    all_entities = []
    chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]

    for chunk in chunks[:5]:  # Limit for initial extraction
        prompt = ENTITY_EXTRACTION_PROMPT.format(text=chunk[:3000])
        result = extract_json(chat([{"role": "user", "content": prompt}]))
        if result and isinstance(result, list):
            all_entities.extend(result)

    return _merge_entities(all_entities)


def _merge_entities(entities):
    """Deduplicate entities by canonical_name."""
    seen = {}
    for e in entities:
        name = e.get("canonical_name", "")
        if not name:
            continue
        if name in seen:
            seen[name]["aliases"] = list(set(
                seen[name].get("aliases", []) + e.get("aliases", [])
            ))
        else:
            seen[name] = e
    return list(seen.values())


def normalize_entity(name, alias_map):
    """Normalize an entity name using the alias map. Returns canonical name or original."""
    name = name.strip()
    if name in alias_map:
        return alias_map[name]
    # Try fuzzy: remove common suffixes
    cleaned = re.sub(r"[之的了么呢吗啊]$", "", name)
    if cleaned in alias_map:
        return alias_map[cleaned]
    return name


def build_alias_map(entities):
    """Build a lookup dict from alias to canonical_name."""
    alias_map = {}
    for e in entities:
        canonical = e["canonical_name"]
        alias_map[canonical] = canonical
        for alias in e.get("aliases", []):
            alias_map[alias] = canonical
    return alias_map
