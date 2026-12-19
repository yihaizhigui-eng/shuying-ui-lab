# -*- coding: utf-8 -*-
"""Selected-script source splitting and final text assembly."""

from __future__ import annotations

import re
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.opening_strategy_memory import (
    build_opening_strategy_instruction,
    classify_opening_strategy,
    infer_opening_strategy_candidates,
)
from shuying_app.features.script_workspace.ending_contract import count_ending_chars, get_ending_contract
from shuying_app.features.script_workspace.opening_contract import (
    build_fallback_story_intro,
    clean_story_intro_text,
    resolve_opening_length_range,
)

_deps = {}


def configure_selected_logic_text_dependencies(**deps):
    _deps.update(deps)
    globals().update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"selected logic dependency not configured: {name}")
    return value


class SelectedLogicTextMixin:
    def is_selected_dialogue_opening_line(self, line):
        text = str(line or "").strip()
        if not text:
            return False
        if re.match(r"^\[(?:增量|旁白|解说|作者|博主|主播|龟龟|六叔)\]", text):
            return False
        return bool(re.match(r"^\[[^\]\r\n]{1,16}\]\s*\S+", text))

    def is_selected_opening_label_line(self, line):
        text = str(line or "").strip()
        return bool(re.match(r"^【?(?:原声|对白|台词|电影原声|原片台词|开头原声).{0,8}】?$", text))

    def get_selected_original_opening_spoken_text(self, text):
        pieces = []
        for raw_line in str(text or "").splitlines():
            line = raw_line.strip()
            if not line or self.is_selected_opening_label_line(line):
                continue
            line = re.sub(r"^\[[^\]\r\n]{1,16}\]\s*", "", line)
            line = re.sub(r"[^\w\u4e00-\u9fff]", "", line)
            if line:
                pieces.append(line)
        return "".join(pieces)

    def estimate_selected_original_opening_seconds(self, text):
        spoken = self.get_selected_original_opening_spoken_text(text)
        if not spoken:
            return 0.0
        return len(spoken) / 4.5

    def build_selected_opening_length_instruction(self, source_text="", original_opening=""):
        opening_min, opening_target, opening_max = resolve_opening_length_range({}, source_text)
        if str(original_opening or "").strip():
            seconds = self.estimate_selected_original_opening_seconds(original_opening)
            return (
                "[开头字数 / 原片开头时长硬规则]\n"
                f"当前已识别真实原片对白开头，预计约 {seconds:.1f} 秒；原片对白开头只允许 10-30 秒，不能低于 10 秒，也不能超过 30 秒。\n"
                "原片对白必须原样放在最前面，不改写、不补写、不重复。\n"
                f"原片对白后必须接一段精选解说承接开头，解说承接部分约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字；"
                "这段继续执行下面的开头钩子写作逻辑，并自然接入正文。"
            )
        return (
            "[开头字数硬规则]\n"
            f"没有真实原片对白开头时，必须生成第一段解说开头，约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字。\n"
            "这段要完成钩子、悬念、主题压力和自然入正文，不能写成短标题、影评摘要或泛泛概念。"
        )

    def is_selected_story_bridge_sentence(self, text):
        compact = re.sub(r"\s+", "", str(text or "").strip())
        if not compact or len(compact) < 4 or len(compact) > 130:
            return False
        if compact.startswith("[") or compact.startswith("【"):
            return False
        if re.search(r"(故事到这里就结束了|好了今天就聊到这里|期待下一部电影)", compact):
            return False
        if re.search(r"^(?:《[^》]{1,40}》|这部电影|这部片|这场)[^。！？]{0,50}(?:得从|还得从|要从|说起|讲起)", compact):
            return False
        if re.search(r"(天地对决|生死对决|正邪较量|命运齿轮|真正的故事)", compact):
            return False
        bridge_pattern = (
            r"(故事|事情|这事|这一切|这场.*?事|这场.*?局|这场.*?麻烦|这场.*?风波).{0,8}"
            r"(要从|得从|还得从|要先从|还要从|先从|开始于|起于|说起|讲起)"
            r"|(?:要说|想讲清楚|想弄明白|想看懂).{0,12}(先看|先说|得先看|得先说|还得从|要从)"
            r"|(?:时间|镜头|画面|故事线).{0,8}(回到|倒回|拉回|拨回|来到|转到|切到)"
            r"|(?:咱们|我们).{0,8}(先看|先说|把时间|把镜头|回到|从.*?说起)"
            r"|(?:先把|先将).{0,8}(时间|镜头|故事线).{0,8}(拉回|拨回|回到|放到)"
            r"|(?:正片|故事一开始|事情一开始).{0,12}(开始|发生|来到|落在)"
            r"|(?:话说回来|说回正片|回到故事|回到电影|回到剧情)"
        )
        return bool(re.search(bridge_pattern, compact))

    def extract_selected_story_bridge_sentence(self, source_text, char_limit=900):
        front_lines = []
        total_chars = 0
        for raw_line in str(source_text or "").splitlines():
            line = raw_line.strip()
            if not line:
                if front_lines:
                    front_lines.append("")
                continue
            if self.is_selected_opening_label_line(line):
                continue
            if self.is_selected_dialogue_opening_line(line):
                continue
            if line.startswith("[增量") or line.startswith("【"):
                continue
            front_lines.append(line)
            total_chars += len(re.sub(r"\s+", "", line))
            if total_chars >= char_limit or len([item for item in front_lines if item.strip()]) >= 14:
                break

        front = "\n".join(front_lines).strip()
        if not front:
            return ""

        candidates = []
        for line in front.splitlines():
            line = line.strip()
            if not line:
                continue
            sentence_parts = [match.group(0).strip() for match in re.finditer(r"[^。！？!?；;\n]{4,130}[。！？!?；;]?", line)]
            candidates.extend(sentence_parts)
            if not sentence_parts:
                candidates.append(line)

        seen = set()
        for sentence in candidates:
            sentence = sentence.strip()
            if not sentence:
                continue
            key = re.sub(r"\s+", "", sentence)
            if key in seen:
                continue
            seen.add(key)
            if self.is_selected_story_bridge_sentence(sentence):
                return sentence
        return ""

    def build_selected_locked_story_intro_text(self, source_text, context=None):
        explicit = clean_story_intro_text((context or {}).get("locked_story_intro_text"))
        if explicit:
            return explicit
        bridge = clean_story_intro_text(self.extract_selected_story_bridge_sentence(source_text))
        if bridge:
            return bridge
        return build_fallback_story_intro(
            source_text,
            opening_style=(context or {}).get("opening_style") or "",
            is_dialogue_line=self.is_selected_dialogue_opening_line,
            is_opening_label_line=self.is_selected_opening_label_line,
        )

    def build_selected_story_bridge_instruction(self, source_text):
        bridge = self.extract_selected_story_bridge_sentence(source_text)
        base = (
            "[起讲承接语迁移规则]\n"
            "承接语不是开头钩子，也不是剧情正文第一句，它是钩子结束后把观众带入故事的“起讲开关”。\n"
            "它应该放在精选开头之后、正式剧情推进之前，单独用一到两句完成，不要塞进开头内部，也不要写成分区标题。\n"
            "可用结构只能落在时间、地点、人物处境、事件起点上，比如“故事还得从两年前说起”“镜头先来到美国的一个小镇”“我们先看余顺天当时的处境”。\n"
            "禁止片名式、主题式、影评式承接：不要写“《片名》这场……得从……说起”“这场天地对决”“真正的故事”“命运齿轮”“一场关于……的较量”。"
        )
        if bridge:
            return (
                base
                + f"\n原稿识别到的起讲句：{bridge}\n"
                "完整成稿必须迁移或改写保留这个起讲功能：可以换说法降低相似度，但不能丢掉“从哪里正式说起”的节奏。"
            )
        return (
            base
            + "\n原稿前部没有稳定识别到起讲句：请根据正文第一场剧情补一条自然承接语，"
            "只交代故事从哪个时间、地点、人物处境说起，不要写“接下来让我们深度分析”这类模板句。"
        )

    def split_selected_text_for_ending_repair(self, text):
        clean = str(text or "").strip()
        if not clean:
            return "", ""

        fixed_start = clean.rfind("故事到这里就结束了")
        if fixed_start >= 0:
            return clean[:fixed_start].rstrip(), clean[fixed_start:].strip()

        blank_matches = list(re.finditer(r"\n\s*\n", clean))
        if blank_matches:
            last_break = blank_matches[-1]
            tail = clean[last_break.end():].strip()
            tail_chars = self.count_wash_text_chars(tail) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", tail))
            if 60 <= tail_chars <= 620:
                return clean[:last_break.start()].rstrip(), tail

        sentence_ends = [match.end() for match in re.finditer(r"[。！？!?][”’』」》]*", clean)]
        if len(sentence_ends) >= 2:
            start = 0
            for pos in reversed([0] + sentence_ends[:-1]):
                tail = clean[pos:].strip()
                tail_chars = self.count_wash_text_chars(tail) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", tail))
                start = pos
                if tail_chars >= 300:
                    break
                if tail_chars > 620:
                    break
            return clean[:start].rstrip(), clean[start:].strip()

        tail_length = min(len(clean), 360)
        return clean[:-tail_length].rstrip(), clean[-tail_length:].strip()

    def get_selected_final_sentence(self, text):
        clean = str(text or "").strip()
        if not clean:
            return ""
        parts = [item.strip() for item in re.split(r"(?<=[。！？!?])\s*", clean) if item.strip()]
        return parts[-1] if parts else clean.splitlines()[-1].strip()

    def normalize_selected_title_key(self, text):
        value = re.sub(r"\s+", "", str(text or ""))
        digit_map = str.maketrans({
            "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
            "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
            "零": "0", "〇": "0", "一": "1", "二": "2", "两": "2",
            "三": "3", "四": "4", "五": "5", "六": "6", "七": "7",
            "八": "8", "九": "9",
        })
        return value.translate(digit_map).strip("《》")

    def validate_selected_pre_contract_ending(self, text, context):
        clean = str(text or "").strip()
        if not clean:
            return False, "成稿为空，无法检查结尾。"

        _, ending = self.split_selected_text_for_ending_repair(clean)
        final_sentence = self.get_selected_final_sentence(ending or clean)
        ending_compact = re.sub(r"\s+", "", ending or clean)
        ending_chars = count_ending_chars(ending or clean)
        ending_contract = get_ending_contract("selected", "movie")
        ending_sentences = [item.strip() for item in re.split(r"(?<=[。！？!?])\s*", ending or clean) if item.strip()]
        movie_name = str((context or {}).get("movie_name") or "").strip().strip("《》")
        movie_key = self.normalize_selected_title_key(movie_name)
        ending_key = self.normalize_selected_title_key(ending_compact)
        presenter_name = str((context or {}).get("presenter_name") or (context or {}).get("presenter_profile") or "XX").strip()
        starts_ok = ending_compact.startswith("故事到这里就结束了")
        length_ok = ending_contract.min_chars <= ending_chars <= ending_contract.max_chars
        sentence_count_ok = len(ending_sentences) >= 8
        story_end_ok = bool(re.search(r"(结束|结局|最后|最终|真相|没能|留下|离开|下场|结尾|收场)", ending_compact))
        review_ok = bool(re.search(r"(后劲|难受|震动|上头|扎心|真正|好看|高级|压抑|沉重|残酷|感悟|余味)", ending_compact))
        afterthought_ok = bool(re.search(r"(我看完|看完.*感觉|我的感觉|我觉着|我觉得)", ending_compact))
        golden_line_ok = bool(re.search(r"(不是.+而是|越.+越|真正.+不是|最.+不是|这部片|这部电影|最|只有|没有人|别把|别等)", ending_compact))
        title_ok = True
        if movie_name and movie_name != "这部作品":
            title_ok = bool(movie_key and movie_key in ending_key)
        elif "这部作品" not in ending_compact:
            title_ok = False
        setting_ok = bool(re.search(
            r"(我觉着|我觉得|看完|后劲|难受|震动|上头|扎心|真正|最难|最疼|最沉|压在|藏着|落在|提醒|愿你|希望)",
            ending_compact,
        ))
        internal_prompt_terms_bad = bool(re.search(
            r"(核心设定|核心冲突|结尾八步法|八步法|片名点题|影评感悟|观后感|金句收尾|现实教育|情感升华|反面教材警示)",
            ending_compact,
        ))
        formula_summary_bad = bool(re.search(
            r"(《[^》]{1,40}》讲的(?:就是|是|正是)|这部(?:片|电影|作品)讲的是|这就是(?:这种|一个|一场)|这才是.{0,12}核心|表面上.{0,80}本质上)",
            re.sub(r"\s+", "", clean),
        ))
        bracketed_summary_bad = bool(re.search(r"[\[【]\s*《[^》]{1,40}》[^]】]{2,140}[\]】]", clean))
        rating_ok = "豆瓣" in ending_compact and bool(re.search(r"(我觉着|我觉得)", ending_compact))
        reality_ok = bool(re.search(r"(现实|教育|情感|升华|反面教材|警示|提醒|告诉我们|生活里|现实里)", ending_compact))
        blessing_ok = bool(re.search(r"(希望|愿)", ending_compact))
        interaction_ok = bool(re.search(r"(如果是你|如果你是|换成你|你会选|你会|你更愿意|你愿意).*?(还是|或者).*?[？?]", ending_compact))
        fixed_close = f"好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是{presenter_name}。期待下一部电影里再次与你见面。"
        fixed_close_ok = fixed_close in (ending or clean)
        final_close_ok = final_sentence == "期待下一部电影里再次与你见面。"

        reasons = []
        if not starts_ok:
            reasons.append("结尾没有以“故事到这里就结束了，”开头")
        if not length_ok:
            reasons.append(
                f"结尾字数未达标，当前约 {ending_chars} 字，"
                f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字"
            )
        if not sentence_count_ok:
            reasons.append("结尾八步没有拆成足够的自然短句")
        if not story_end_ok:
            reasons.append("结尾没有交代故事结局")
        if not review_ok:
            reasons.append("结尾缺少影评感悟")
        if not afterthought_ok:
            reasons.append("结尾缺少观后感")
        if not golden_line_ok:
            reasons.append("结尾缺少金句收束")
        if not title_ok:
            reasons.append("结尾没有带出《片名》")
        if not setting_ok:
            reasons.append("结尾缺少贴着前文剧情的真实口播判断")
        if internal_prompt_terms_bad:
            reasons.append("结尾出现内部提示词术语")
        if formula_summary_bad:
            reasons.append("成稿出现提示词公式化总结句")
        if bracketed_summary_bad:
            reasons.append("成稿出现方括号包裹的总结句")
        if not rating_ok:
            reasons.append("结尾缺少豆瓣评分相关表达 + 我觉着")
        if not reality_ok:
            reasons.append("结尾缺少现实教育、情感升华或反面教材警示")
        if not blessing_ok:
            reasons.append("结尾缺少“希望/愿”祝福")
        if not interaction_ok:
            reasons.append("结尾缺少二选一互动问题")
        if not fixed_close_ok:
            reasons.append("结尾没有使用固定收尾")
        if not final_close_ok:
            reasons.append("最后一句不是固定收尾的结尾句")
        return not reasons, "；".join(reasons)

    def extract_selected_opening_excerpt(self, text, char_limit=260):
        lines = []
        char_count = 0
        for raw_line in str(text or "").splitlines():
            line = raw_line.strip()
            if not line:
                if lines:
                    break
                continue
            if re.fullmatch(r"\d{1,5}", line):
                continue
            if line.startswith("[增量") or line.startswith("【"):
                continue
            lines.append(line)
            char_count += len(re.sub(r"\s+", "", line))
            if char_count >= char_limit:
                break
            if len(lines) >= 5 and not self.is_selected_dialogue_opening_line(line):
                break
        return "\n".join(lines).strip()

    def classify_selected_opening_hook_style(self, opening):
        return classify_opening_strategy(opening)

    def infer_selected_opening_style_candidates(self, source_text, original_opening=""):
        return infer_opening_strategy_candidates(source_text, original_opening)

    def collect_selected_learning_opening_references(self, source_text, original_opening="", limit=4):
        rows = []
        if hasattr(self, "iter_builtin_style_samples"):
            try:
                rows.extend(self.iter_builtin_style_samples() or [])
            except Exception:
                rows = []
        if hasattr(self, "load_style_memory_index"):
            try:
                index = self.load_style_memory_index()
                entries = index.get("entries") if isinstance(index, dict) else []
                sample_dir = None
                try:
                    from shuying_app.features.style_memory.logic import ensure_style_memory_dir
                    sample_dir = ensure_style_memory_dir()
                except Exception:
                    sample_dir = None
                for entry in entries[:24]:
                    text = ""
                    sample_file = str(entry.get("sample_file") or "").strip() if isinstance(entry, dict) else ""
                    if sample_dir and sample_file:
                        path = sample_dir / sample_file
                        try:
                            text = path.read_text(encoding="utf-8")
                        except OSError:
                            text = ""
                    if not text and isinstance(entry, dict):
                        examples = entry.get("examples") if isinstance(entry.get("examples"), list) else []
                        text = "\n".join(str(item) for item in examples[:4])
                    if text:
                        rows.append({"title": entry.get("movie_name") or entry.get("sample_title") or "学习样稿", "text": text})
            except Exception:
                pass

        wanted = self.infer_selected_opening_style_candidates(source_text, original_opening)
        selected = []
        seen = set()
        for row in rows:
            opening = self.extract_selected_opening_excerpt(row.get("text") or "")
            if self.count_wash_text_chars(opening) < 40 if hasattr(self, "count_wash_text_chars") else len(opening) < 40:
                continue
            style = self.classify_selected_opening_hook_style(opening)
            if style not in wanted and len(selected) >= max(1, limit // 2):
                continue
            key = re.sub(r"\s+", "", opening)[:80]
            if key in seen:
                continue
            seen.add(key)
            selected.append({"style": style, "opening": opening, "title": str(row.get("title") or "学习样稿")})
            if len(selected) >= limit:
                break
        return selected[:limit]

    def build_selected_opening_hook_instruction(self, source_text, original_opening="", preferred_style=""):
        references = self.collect_selected_learning_opening_references(source_text, original_opening, limit=4)
        reference_lines = []
        for item in references:
            opening = re.sub(r"\s+", " ", item.get("opening") or "").strip()
            if len(opening) > 130:
                opening = opening[:130].rstrip() + "..."
            reference_lines.append(f"- 学习库样稿结构参考：{item.get('style')}；只学习钩子组织方式，不复用句子：{opening}")
        if not reference_lines:
            reference_lines.append("- 学习库样稿结构参考：先抓角色处境，再给具体压力和选择，不用空泛设问。")
        return build_opening_strategy_instruction(
            source_text,
            original_opening,
            mode="selected",
            length_instruction=self.build_selected_opening_length_instruction(source_text, original_opening),
            reference_lines=reference_lines,
            preferred_style=preferred_style,
        )

    def split_selected_original_opening(self, source_text):
        lines = str(source_text or "").splitlines()
        nonempty_count = sum(1 for line in lines if line.strip())
        if nonempty_count < 8:
            return "", str(source_text or "").strip()

        first_nonempty = next((index for index, line in enumerate(lines) if line.strip()), None)
        if first_nonempty is None:
            return "", str(source_text or "").strip()

        label_indexes = set()
        start_index = first_nonempty
        if self.is_selected_opening_label_line(lines[start_index]):
            label_indexes.add(start_index)
            start_index = next((index for index in range(start_index + 1, len(lines)) if lines[index].strip()), None)
            if start_index is None:
                return "", str(source_text or "").strip()

        if not self.is_selected_dialogue_opening_line(lines[start_index]):
            return "", str(source_text or "").strip()

        opening = []
        opening_indexes = set(label_indexes)
        dialogue_count = 0
        for index in range(start_index, len(lines)):
            line = lines[index]
            if not line.strip():
                if opening:
                    opening.append(line)
                    opening_indexes.add(index)
                continue
            if not self.is_selected_dialogue_opening_line(line):
                break
            candidate = opening + [line]
            candidate_seconds = self.estimate_selected_original_opening_seconds("\n".join(candidate))
            current_seconds = self.estimate_selected_original_opening_seconds("\n".join(opening))
            if opening and current_seconds >= 10 and candidate_seconds > 30:
                break
            if not opening and candidate_seconds > 30:
                return "", str(source_text or "").strip()
            opening.append(line)
            opening_indexes.add(index)
            dialogue_count += 1
            if self.estimate_selected_original_opening_seconds("\n".join(opening)) >= 30:
                break

        opening_seconds = self.estimate_selected_original_opening_seconds("\n".join(opening))
        if dialogue_count <= 0 or opening_seconds < 10 or opening_seconds > 30:
            return "", str(source_text or "").strip()

        rest = [line for index, line in enumerate(lines) if index not in opening_indexes]
        opening_text = "\n".join(opening).strip()
        rest_text = "\n".join(rest).strip()
        if not rest_text:
            return "", str(source_text or "").strip()
        return opening_text, rest_text

    def format_selected_live_output(self, original_opening="", body="", ending="", opening="", intro=""):
        parts = []
        if original_opening:
            parts.append("【原声开头（保留）】\n" + original_opening.strip())
        if opening:
            parts.append("【深度开头】\n" + opening.strip())
        if intro:
            parts.append("【故事引入】\n" + intro.strip())
        if body:
            parts.append("【剧情分析】\n" + body.strip())
        if ending:
            parts.append("【结尾升华】\n" + ending.strip())
        return "\n\n".join(parts).strip()
