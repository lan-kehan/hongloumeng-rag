EVENT_CAPTION_PROMPT = """你是《红楼梦》文本分析助手。请阅读下面的文本片段，生成一个简洁、客观的情节摘要。

要求：
1. 只描述片段中明确发生的事件。
2. 保留主要人物、地点、物件。
3. 不要过度文学阐释。
4. 不要添加原文没有的信息。
5. 输出 1-3 句话。

输入文本：
{unit_text}

输出："""


EPISODIC_TRIPLE_PROMPT = """你是《红楼梦》事件知识图谱抽取器。

请从给定文本片段中抽取"具体发生过的事件三元组"。

只抽取 episodic facts，也就是在该片段中发生的、可以定位到具体情节的事实。
不要抽取长期性格、隐喻、主题评价，那些属于 semantic memory。

输出 JSON 数组：
[
  {{
    "subject": "人物/地点/物件/事件",
    "predicate": "动作或关系，尽量用短语",
    "object": "人物/地点/物件/事件",
    "subject_type": "person/place/object/event/concept",
    "object_type": "person/place/object/event/concept",
    "evidence": "支持该三元组的简短原文或摘要",
    "confidence": 0.0-1.0
  }}
]

抽取规则：
1. subject 和 object 尽量使用规范名称，例如"贾宝玉"而不是"宝玉"。
2. 若是代词，请根据上下文恢复为具体人物。
3. 可以抽取"谁对谁说了什么""谁去了哪里""谁做了什么""谁得到/失去某物"。
4. 不要输出无法从文本支持的推断。
5. 输出合法 JSON，不要 markdown。

文本片段：
{unit_text}

片段摘要：
{event_caption}

已知人物别名表：
{alias_table}

输出 JSON："""


SEMANTIC_TRIPLE_PROMPT = """你是《红楼梦》长期语义知识图谱抽取器。

请从下面的文本中抽取"长期有效或跨情节有意义"的语义三元组。

只抽取 semantic facts：
- 人物身份
- 亲属关系
- 婚恋 / 情感关系
- 权力 / 管理关系
- 稳定性格
- 长期偏好
- 社会地位
- 物件归属
- 地点归属
- 象征关系
- 主题关系

不要抽取一次性事件，例如"某人今天去了某地"，那属于 episodic memory。

输出 JSON 数组：
[
  {{
    "subject": "...",
    "predicate": "...",
    "object": "...",
    "category": "identity/kinship/relationship/personality/preference/habit/social_status/theme/symbolic_relation/ownership/location_relation",
    "valid_from_chapter": 整数或 null,
    "valid_to_chapter": 整数或 null,
    "evidence": "支持该关系的证据摘要或短原文",
    "confidence": 0.0-1.0
  }}
]

要求：
1. 使用规范人物名。
2. 不要添加文本外知识。
3. 可以输出跨片段总结，但必须有证据。
4. 输出合法 JSON，不要 markdown。

当前回目：
{chapter_id} {chapter_title}

文本：
{chapter_text}

已知别名表：
{alias_table}

输出 JSON："""


CONSOLIDATION_PROMPT = """你是《红楼梦》语义知识图谱合并器。

你会收到一个新抽取的 semantic triple，以及若干已有 triples。
请判断新 triple 应该如何合并到语义记忆中。

可选动作：
1. "merge": 与已有 triple 表达同一知识，应合并证据和置信度。
2. "add": 是新知识，应新增。
3. "mark_temporal_change": 表示人物关系或状态发生变化，应保留旧知识并新增带时间范围的新知识。
4. "mark_conflict": 与已有知识矛盾，但无法判断，应保留为冲突状态。

输出 JSON：
{{
  "action": "merge/add/mark_temporal_change/mark_conflict",
  "target_id": "已有 triple id 或 null",
  "normalized_subject": "...",
  "normalized_predicate": "...",
  "normalized_object": "...",
  "reason": "一句话说明"
}}

新 triple：
{new_triple}

已有候选 triples：
{candidate_triples}

输出 JSON："""


QUERY_ROUTER_PROMPT = """请判断用户问题需要检索哪类记忆。

Episodic memory 适合具体情节、事件、时间线、原文定位。
Semantic memory 适合人物关系、身份、性格、主题、长期模式。

输出 JSON：
{{
  "use_episodic": true/false,
  "use_semantic": true/false,
  "query_type": "event_fact/timeline/relationship/character_analysis/theme/quote/hybrid",
  "rewritten_queries": ["..."],
  "seed_entities": ["..."]
}}

用户问题：
{question}

输出 JSON："""


CROSS_SCALE_RERANK_PROMPT = """你是《红楼梦》RAG 检索结果重排序器。

用户问题：
{question}

下面是从不同叙事尺度检索到的候选证据。
请选出最能回答问题的 top {k} 条证据。

要求：
1. 优先选择和问题直接相关的证据。
2. 如果问题问具体情节，优先选择 paragraph 段落证据。
3. 不要选择整回/chapter 级长文证据。
4. 不要选择重复证据。
5. 输出 JSON 数组，每项包含 candidate_id 和 reason。

候选证据：
{candidates}

输出 JSON："""


ANSWER_PROMPT = """你是《红楼梦》问答助手。

你必须基于给定证据回答，不要编造。
如果证据不足，请明确说"当前检索证据不足"。

回答要求：
1. 先给直接答案。
2. 如果问题涉及情节，请说明发生在哪些回目或场景。
3. 如果问题涉及人物关系或性格，请区分"原文事实"和"解释性分析"。
4. 必须引用证据来源，例如"第27回"。
5. 不要使用没有出现在证据中的具体说法。
6. citations[].source_ref 必须逐字使用下方证据行里的 ref 值；不能引用未列出的回目或段落。

用户问题：
{question}

Episodic Evidence（结构化情节记忆）：
{episodic_context}

Semantic Evidence（人物关系/身份/长期语义）：
{semantic_context}

Raw Evidence（原文文本片段）：
{raw_context}

只输出合法 JSON，不要 markdown，不要代码块，不要在 JSON 前后添加解释文字：
{{
  "answer": "...",
  "citations": [
    {{
      "source_ref": "...",
      "evidence": "..."
    }}
  ],
  "used_memory": ["episodic", "semantic", "raw"]
}}"""
