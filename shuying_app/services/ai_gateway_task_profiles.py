# -*- coding: utf-8 -*-
"""Task profiles for AI gateway scheduling.

The gateway owns transport and first-pass delivery boundaries only. Feature
modules keep customer-facing writing rules, dynamic budgets, and validation.
"""

from __future__ import annotations

from copy import deepcopy

from shuying_app.services.ai_models import is_gemini_model, is_gpt_model, is_openai_reasoning_model


AI_TASK_INTERNAL_KEYS = (
    "task_kind",
    "ai_task_kind",
    "_ai_task_kind",
    "task_profile",
    "_task_profile",
    "task_priority",
    "_task_priority",
)

AI_TASK_TIMEOUT_KEYS = (
    "request_timeout",
    "_request_timeout",
    "transport_timeout",
    "_transport_timeout",
)

AI_TASK_ALIASES = {
    "copywriting_full": "video_copywriting_full_generation",
    "copywriting_ratio": "video_copywriting_increment_ratio",
    "video_recognition_script": "video_recognition_script_generation",
    "video_recognition_script_generation": "video_recognition_script_generation",
    "video_recognition_script_quality": "video_recognition_script_quality_review",
    "video_recognition_script_quality_review": "video_recognition_script_quality_review",
    "video_copywriting_humanization_review": "video_copywriting_humanization_review",
    "style_memory_prompt_optimizer": "style_memory_prompt_optimizer",
    "skill_dispatch": "skill_dispatch",
    "video_recognition": "video_copywriting_recognition_batch",
    "video_recognition_batch": "video_copywriting_recognition_batch",
    "subtitle_dialogue": "subtitle_dialogue_marker",
    "subtitle_ocr": "subtitle_ocr_correction",
    "subtitle_audio": "subtitle_audio_fusion",
    "dialogue_review": "dialogue_review",
    "asr_audio_calibration": "video_copywriting_asr_audio_calibration",
    "selected_full": "selected_full_generation",
    "selected_repair": "selected_repair",
    "selected_increment": "selected_increment_ratio_repair",
    "wash_full": "wash_full_generation",
    "wash_repair": "wash_repair",
    "wash_short": "wash_short",
    "wash_increment_ratio": "wash_increment_ratio",
    "wash_tv_ending": "wash_tv_ending",
    "selected_tv_ending": "selected_tv_ending",
    "movie_rating": "movie_rating_lookup",
}

VIDEO_COPYWRITING_GATEWAY_STRUCTURE_RULES = (
    "【网关稳定边界：电影解说文案】\n"
    "这里只管单次请求的稳定交付，不追加固定写作模板，也不覆盖客户本次提示词、通用提示词、Skill、学习库或界面设置。\n"
    "完整识别资料是事实和时间线来源；人名、关系、结局、评分、热评和原声台词没有证据时不要编造，改成旁白转述或不写。\n"
    "客户本次明确写出的字数、比例、格式、口吻、开头和结尾要求必须按本轮解析结果执行；没有写出的要求不要从旧任务继承。\n"
    "一次完整返回最终正文，不输出计划、预算、验收报告、后台规则名、检查过程或续写请求。"
)

AI_TASK_PROFILES = {
    "video_copywriting_full_generation": {
        "label": "视频文案整稿生成",
        "request_timeout": 540,
        "retries": 0,
        "retry_delays": (),
        "prefer_stream": True,
        "priority": "foreground",
        "model_payload_overrides": [
            {
                "family": ("gemini",),
                "payload": {"gemini_thinking_level": "low"},
            },
            {
                "family": ("openai_reasoning",),
                "payload": {"reasoning_effort": "low"},
            },
        ],
        "gateway_system_prompt": (
            "【网关任务画像：电影解说整稿】\n"
            "这是单次整稿生成任务，不分段、不续写、不压缩完整识别资料、不切换 API、不触发整稿重写。\n"
            "网关只提供稳定执行边界，不能给客户追加固定风格、固定比例或固定话术。\n"
            "正式输出必须按当前完整识别资料的时间线写到影片真实结局，再完成客户本次要求的固定收尾。\n"
            "如果客户本次提示词、通用提示词、Skill 或界面设置之间出现冲突，优先执行客户本次明确写出的要求；仍冲突时按事实证据和成稿完整性取舍。\n"
            "最终只输出电影解说正文，不输出执行说明、预算、验收、检查过程、后台规则名或模型自我解释。"
        ),
    },
    "video_recognition_script_generation": {
        "label": "视频识别文案整稿生成",
        "request_timeout": 600,
        "retries": 0,
        "retry_delays": (),
        "prefer_stream": True,
        "priority": "foreground",
        "model_payload_overrides": [
            {
                "family": ("gemini",),
                "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False},
            },
            {
                "family": ("openai_reasoning",),
                "payload": {"reasoning_effort": "low"},
            },
        ],
        "gateway_system_prompt": (
            "【网关任务画像：视频识别文案整稿】\n"
            "这是视频识别组件专用生成路线，不和精选作品、爆款洗稿共用写作策略。\n"
            "网关只负责单次请求稳定交付边界，不做正文补写、正文裁剪、备用模型切换或旧模板续写。\n"
            "完整识别资料是事实和时间线来源；最终必须只输出一篇从开头到真实结局的电影解说正文。\n"
            "客户本次明确写出的字数、对白比例、格式、开头、结尾、口吻和禁用表达，优先级高于历史任务和默认模板。\n"
            "如果容量冲突，先保真实结局、主线因果、事实正确和真实对白，再压缩空泛分析、重复动作和拉片式清单。\n"
            "最终不要输出计划、预算、验收报告、自检过程、后台规则名、模型画像说明或继续请求。"
        ),
    },
    "video_recognition_script_quality_review": {
        "label": "视频识别文案AI口播质量评审",
        "request_timeout": 120,
        "retries": 0,
        "retry_delays": (),
        "prefer_stream": False,
        "priority": "background",
        "model_payload_overrides": [
            {
                "family": ("gemini",),
                "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False},
            },
            {
                "family": ("openai_reasoning",),
                "payload": {"reasoning_effort": "low"},
            },
        ],
        "gateway_system_prompt": (
            "【网关任务画像：视频识别文案AI口播质量评审】\n"
            "这是述影 API 商业成稿评审任务，只判断质量和问题，不改写正文、不追加正文、不裁剪正文、不触发重写。\n"
            "严重事实错、假对白、结局缺失可以列入 blocking_issues；口播感、爆点、画面感和学习库贴合度只给质量建议。\n"
            "最终必须只输出 JSON。"
        ),
    },
    "video_copywriting_humanization_review": {
        "label": "视频文案AI味审查",
        "request_timeout": 120,
        "retries": 1,
        "retry_delays": (1.5,),
        "prefer_stream": False,
        "priority": "foreground",
        "gateway_system_prompt": (
            "【网关任务画像：视频文案AI味审查】\n"
            "这是只读审查任务，只定位模板句、口癖硬插、假深度、机械转场和节奏问题。\n"
            "禁止改写正文，禁止新增剧情，禁止修改角色名、数字、时间线和原声对白；最终只输出 JSON。"
        ),
    },
    "style_memory_prompt_optimizer": {
        "label": "可信真人风格档案提炼",
        "request_timeout": 120,
        "retries": 1,
        "retry_delays": (1.5,),
        "prefer_stream": False,
        "priority": "background",
        "gateway_system_prompt": (
            "【网关任务画像：可信真人风格档案提炼】\n"
            "输入只允许来自视频提取字幕和用户主动上传文案。只提炼表达方式，不保存剧情、片名、人物名、结局、数字、对白或原句。\n"
            "禁止从 AI 生成稿、精选稿、洗稿稿、复制稿或导出稿学习；最终只输出指定 JSON。"
        ),
    },
    "skill_dispatch": {
        "label": "Skill 调度 Agent",
        "request_timeout": 25,
        "retries": 0,
        "retry_delays": (),
        "prefer_stream": False,
        "priority": "background",
        "model_payload_overrides": [
            {
                "family": ("gemini",),
                "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False},
            },
            {
                "family": ("openai_reasoning",),
                "payload": {"reasoning_effort": "low"},
            },
        ],
        "gateway_system_prompt": (
            "【网关任务画像：Skill 调度】\n"
            "这是只读分类任务，只能在候选 Skill 中选择当前请求应该调用的 Skill。"
            "禁止创作文案、禁止改写 Skill、禁止输出解释性段落；最终必须只输出指定 JSON。"
        ),
    },
    "video_copywriting_increment_ratio": {
        "label": "视频文案增量占比质检",
        "request_timeout": 10,
        "retries": 0,
        "retry_delays": (),
        "prefer_stream": False,
        "priority": "background",
    },
}

AI_TASK_PROFILES["wash_full_generation"] = {
    "label": "wash full generation",
    "request_timeout": 720,
    "retries": 0,
    "retry_delays": (),
    "prefer_stream": True,
    "priority": "foreground",
    "model_payload_overrides": [
        {
            "family": ("gemini",),
            "payload": {"gemini_thinking_level": "low"},
        },
        {
            "family": ("openai_reasoning",),
            "payload": {"reasoning_effort": "low"},
        },
    ],
    "gateway_system_prompt": (
        "【网关任务边界：爆款洗稿整稿】\n"
        "这是单次整稿洗稿生成任务，不分段、不续写、不追加二次大模型审稿。\n"
        "必须在本次回答内完成剧情完整、降重、字数、增量和格式要求；只输出最终口播稿，不输出计划、验收报告或解释。"
    ),
}

AI_TASK_PROFILES.update(
    {
        "selected_full_generation": {
            "label": "selected full generation",
            "request_timeout": 540,
            "retries": 0,
            "retry_delays": (),
            "prefer_stream": True,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "selected_tv_ending": {
            "label": "精选电视剧专用结尾",
            "request_timeout": 120,
            "retries": 0,
            "retry_delays": (),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
            "gateway_system_prompt": (
                "【网关任务边界：精选电视剧专用结尾】\n"
                "这是主成稿完成后的独立单次结尾任务，不与普通补结尾共用提示词或处理路线。\n"
                "只能依据本次传入的完整当前成稿总结人物结果、核心冲突、选择后果并完成情绪升华。\n"
                "必须在内部判断成稿覆盖范围，但禁止输出判断过程；禁止补写后续、评分、热评、对白或成稿中没有出现的事实；只输出新增结尾正文。"
            ),
        },
        "selected_repair": {
            "label": "selected repair",
            "request_timeout": 420,
            "retries": 1,
            "retry_delays": (2.0,),
            "prefer_stream": True,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "selected_increment_ratio_repair": {
            "label": "selected increment ratio repair",
            "request_timeout": 180,
            "retries": 0,
            "retry_delays": (),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "wash_repair": {
            "label": "wash repair",
            "request_timeout": 360,
            "retries": 1,
            "retry_delays": (2.0,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "wash_tv_ending": {
            "label": "爆款电视剧专用结尾",
            "request_timeout": 120,
            "retries": 0,
            "retry_delays": (),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
            "gateway_system_prompt": (
                "【网关任务边界：爆款电视剧专用结尾】\n"
                "这是主成稿完成后的独立单次结尾任务，不与普通补结尾共用提示词或处理路线。\n"
                "只能依据本次传入的完整当前成稿总结人物结果、核心冲突、选择后果并完成情绪升华。\n"
                "必须在内部判断成稿覆盖范围，但禁止输出判断过程；禁止补写后续、评分、热评、对白或成稿中没有出现的事实；只输出新增结尾正文。"
            ),
        },
        "wash_short": {
            "label": "wash short",
            "request_timeout": 180,
            "retries": 1,
            "retry_delays": (1.2,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "wash_increment_ratio": {
            "label": "wash increment ratio",
            "request_timeout": 18,
            "retries": 0,
            "retry_delays": (),
            "prefer_stream": False,
            "priority": "background",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "movie_rating_lookup": {
            "label": "movie rating lookup",
            "request_timeout": 45,
            "retries": 1,
            "retry_delays": (1.0,),
            "prefer_stream": False,
            "priority": "background",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "subtitle_dialogue_marker": {
            "label": "subtitle dialogue marker",
            "request_timeout": 120,
            "retries": 1,
            "retry_delays": (1.2,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "medium"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "subtitle_ocr_correction": {
            "label": "subtitle ocr correction",
            "request_timeout": 90,
            "retries": 1,
            "retry_delays": (1.2,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "medium"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "subtitle_audio_fusion": {
            "label": "subtitle audio fusion",
            "request_timeout": 180,
            "retries": 1,
            "retry_delays": (2.0,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "low", "gemini_include_thoughts": False}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
            "gateway_system_prompt": (
                "【网关任务边界：字幕原声定稿】\n"
                "这是逐字听写和 OCR 校准任务，不是文案创作。必须保留字幕ID和原始顺序，只输出指定 JSON。\n"
                "禁止润色、概括、扩写、翻译、补剧情或输出检查过程。"
            ),
        },
        "dialogue_review": {
            "label": "dialogue review",
            "request_timeout": 120,
            "retries": 1,
            "retry_delays": (1.2,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "medium"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "video_copywriting_asr_audio_calibration": {
            "label": "video copywriting asr audio calibration",
            "request_timeout": 120,
            "retries": 1,
            "retry_delays": (1.2,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "medium"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
        "video_copywriting_recognition_batch": {
            "label": "video recognition batch",
            "request_timeout": 300,
            "retries": 1,
            "retry_delays": (1.5,),
            "prefer_stream": False,
            "priority": "foreground",
            "model_payload_overrides": [
                {"family": ("gemini",), "payload": {"gemini_thinking_level": "medium"}},
                {"family": ("openai_reasoning",), "payload": {"reasoning_effort": "low"}},
            ],
        },
    }
)

for _copywriting_task_kind in (
    "video_copywriting_full_generation",
    "video_recognition_script_generation",
):
    _profile = AI_TASK_PROFILES.get(_copywriting_task_kind, {})
    _existing_prompt = str(_profile.get("gateway_system_prompt") or "").strip()
    _profile["gateway_system_prompt"] = (
        f"{_existing_prompt}\n\n{VIDEO_COPYWRITING_GATEWAY_STRUCTURE_RULES}".strip()
        if _existing_prompt
        else VIDEO_COPYWRITING_GATEWAY_STRUCTURE_RULES
    )


def normalize_ai_task_kind(task_kind):
    value = str(task_kind or "").strip()
    if not value:
        return ""
    return AI_TASK_ALIASES.get(value, value)


def get_ai_task_profile(task_kind):
    normalized = normalize_ai_task_kind(task_kind)
    profile = AI_TASK_PROFILES.get(normalized)
    return deepcopy(profile) if profile else {}


def get_ai_task_gateway_system_prompt(task_kind):
    profile = get_ai_task_profile(task_kind)
    return str(profile.get("gateway_system_prompt") or "").strip()


def get_ai_task_payload_overrides(task_kind, *, model=""):
    profile = get_ai_task_profile(task_kind)
    model_text = str(model or "").strip().lower()
    result = {}
    base_payload = profile.get("payload_overrides")
    if isinstance(base_payload, dict):
        result.update(deepcopy(base_payload))
    for entry in profile.get("model_payload_overrides") or ():
        if not isinstance(entry, dict):
            continue
        payload = entry.get("payload")
        if not isinstance(payload, dict):
            continue
        families = entry.get("family") or entry.get("families") or ()
        if isinstance(families, str):
            families = (families,)
        family_matched = False
        for family in families:
            family = str(family or "").strip().lower()
            if family in {"gemin", "gemini"} and is_gemini_model(model):
                family_matched = True
                break
            if family in {"gpt", "openai"} and is_gpt_model(model):
                family_matched = True
                break
            if family in {"openai_reasoning", "reasoning"} and is_openai_reasoning_model(model):
                family_matched = True
                break
        matches = entry.get("match") or entry.get("matches") or ()
        if isinstance(matches, str):
            matches = (matches,)
        text_matched = bool(matches) and any(str(item or "").lower() in model_text for item in matches)
        if family_matched or text_matched or (not families and not matches):
            result.update(deepcopy(payload))
    return result


def pop_ai_task_kind(options):
    for key in ("task_kind", "ai_task_kind", "_ai_task_kind"):
        if key in options:
            return normalize_ai_task_kind(options.pop(key))
    profile = options.pop("task_profile", None) if "task_profile" in options else None
    if profile is None and "_task_profile" in options:
        profile = options.pop("_task_profile")
    if isinstance(profile, dict):
        return normalize_ai_task_kind(profile.get("kind") or profile.get("task_kind"))
    return normalize_ai_task_kind(profile)


def strip_ai_task_internal_options(options):
    for key in AI_TASK_INTERNAL_KEYS:
        options.pop(key, None)
    return options


def has_timeout_override(options):
    return any(key in options and options.get(key) is not None for key in AI_TASK_TIMEOUT_KEYS)


def apply_ai_task_profile(
    options,
    *,
    retries=None,
    retry_delays=None,
    default_retries=2,
    default_retry_delays=(1.0, 2.5),
):
    merged_options = dict(options or {})
    task_kind = pop_ai_task_kind(merged_options)
    profile = get_ai_task_profile(task_kind)

    if profile and not has_timeout_override(merged_options):
        merged_options["request_timeout"] = profile.get("request_timeout")
    if retries is None:
        retries = profile.get("retries", default_retries) if profile else default_retries
    if retry_delays is None:
        retry_delays = profile.get("retry_delays", default_retry_delays) if profile else default_retry_delays

    strip_ai_task_internal_options(merged_options)
    return task_kind, max(int(retries or 0), 0), tuple(retry_delays or ()), merged_options


def get_ai_task_hard_timeout_slack(request_timeout):
    try:
        timeout = int(float(request_timeout or 0))
    except (TypeError, ValueError):
        timeout = 0
    if timeout <= 0:
        return 0
    return timeout + max(8, int(timeout * 0.16))
