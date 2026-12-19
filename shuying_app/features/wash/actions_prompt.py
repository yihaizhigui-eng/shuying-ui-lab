# -*- coding: utf-8 -*-
"""Wash step state and prompt construction actions."""

from __future__ import annotations

import re

_deps = {}
VIDEO_COPYWRITING_ORIGINAL_RATIO_PLACEHOLDER = ""
WASH_SIMILARITY_LIMIT = 45
WASH_SIMILARITY_REPAIR_TARGET = 40


def configure_actions_prompt_dependencies(**deps):
    global VIDEO_COPYWRITING_ORIGINAL_RATIO_PLACEHOLDER, WASH_SIMILARITY_LIMIT, WASH_SIMILARITY_REPAIR_TARGET
    _deps.update(deps)
    VIDEO_COPYWRITING_ORIGINAL_RATIO_PLACEHOLDER = deps.get(
        "VIDEO_COPYWRITING_ORIGINAL_RATIO_PLACEHOLDER",
        VIDEO_COPYWRITING_ORIGINAL_RATIO_PLACEHOLDER,
    )
    WASH_SIMILARITY_LIMIT = deps.get("WASH_SIMILARITY_LIMIT", WASH_SIMILARITY_LIMIT)
    WASH_SIMILARITY_REPAIR_TARGET = deps.get("WASH_SIMILARITY_REPAIR_TARGET", WASH_SIMILARITY_REPAIR_TARGET)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash action dependency not configured: {name}")
    return value


def format_wash_increment_points(*args, **kwargs):
    return _dep("format_wash_increment_points")(*args, **kwargs)

class WashPromptActionsMixin:
    def get_writing_nav_title(self):
        if getattr(self, "active_module", "") == "selected":
            return "精选作品（签约前）"
        return "爆款洗稿（签约后）"

    def refresh_step_state(self):
        nav_title = self.get_writing_nav_title()
        self.active_nav_title = nav_title
        self.current_task_label.configure(text=nav_title)
        active = self.active_step.get()

        for step, button in self.prompt_step_buttons.items():
            if step == active:
                button.configure(bg=self.colors["cyan"], fg="#04101a")
            else:
                button.configure(bg="#1a2638", fg=self.colors["muted"])

        for title, card in self.nav_cards.items():
            card.set_active(title == nav_title)

    def refresh_prompt(self):
        self.refresh_step_state()

        if hasattr(self, "prompt_title") and self.prompt_title.winfo_exists():
            self.prompt_title.configure(text="AI 自动处理")
        if hasattr(self, "prompt_hint") and self.prompt_hint.winfo_exists():
            self.prompt_hint.configure(text="导入 TXT 后点击 AI 生成，后台会自动完成全流程。")

    def build_prompt(self):
        script = self.get_script()
        step = self.active_step.get()
        if step == 1:
            return self.build_step_one_prompt(script)
        if step == 2:
            return self.build_step_two_prompt(script)
        return self.build_step_three_prompt(script)

    def build_step_one_prompt(self, script, movie_name=None, reference_link=None):
        movie_name = movie_name if movie_name is not None else self.get_movie_name()
        reference_link = reference_link if reference_link is not None else self.get_reference_link()
        body = script or "请在这里粘贴需要洗稿改写的 TXT 文案。"
        return f"""我希望您扮演一个电影解说原创重构专家，我会给你一段文案。请按下面要求完成第一步“事实拆解重构”。

核心要求：
1. 先拆事实再写作：先在内部提取场景、人物、动作、结果、关系变化、因果、对白证据和必要转场，不输出这份清单。
2. 不改剧情信息：不改变原故事的剧情走向和核心信息，情节发展顺序、关键细节、人物关系和最后结局必须完整保留。
3. 按事件簇重新讲述：禁止逐行对应、逐句换词和同义词替换。可以合并同一动作链，也可以拆开关键冲突；重新安排主语、因果顺序、停顿位置、转场和判断落点。
4. 不用网络俗语：避免使用“你敢信”“简直离谱”“兄弟们”等网络流行语或过度夸张语气，保持自然、耐听。
5. 适配多种风格：语言风格要通用，适用于悬疑、爱情、热血、悲情等各类电影。
6. 避开平台词和敏感词：文案中不要出现“抖音”等平台词、违禁词或敏感词，必要时改成自然、委婉、可口播的安全表达，不用生硬谐音绕过。
7. 原创风险检查：相似度只在成稿后用于发现连续复用风险，不是写作目标。不要为了追低百分比扩写、绕写或编造新剧情；默认总字数仍控制为原文案增加 5%-6%。
8. 补足标点：改写后的文案请补上标点符号，方便配音有顿挫；不要在中文句子中间插入空格，遇到太长的语句请用逗号、句号或自然换行处理。
9. 深度要硬：只写当前场景独有的原因、代价、潜台词或关系变化；凡是能套到其他电影上的空泛分析都删除。

特殊保留规则：
1. 所有以 [角色名] 开头的对白行，必须原样保留，不改写、不增量、不删减；方括号里只保留角色名，不要加“台词”两个字。
2. 只输出改写后的完整文案，不要解释过程，不要输出标题。

电影名称：{movie_name}
对标链接/备注：{reference_link}

需要改写的 TXT 文案如下：
{body}"""

    def build_step_two_prompt(self, script, movie_name=None, presenter_name=None, reference_link=None, intro_rule=None, presenter_intro=None):
        movie_name = movie_name if movie_name is not None else self.get_movie_name()
        presenter_name = presenter_name if presenter_name is not None else self.get_presenter_name()
        reference_link = reference_link if reference_link is not None else self.get_reference_link()
        intro_sentence = self.build_presenter_movie_intro_sentence(movie_name, presenter_name, presenter_intro)
        intro_rule = intro_rule or f"请在正文开头 300 字之后的自然位置加入这一句话，不要放在文案开头，不要放在前 300 字内：{intro_sentence}"
        body = script or "请在这里粘贴第 1 步改写后的文案。"
        return f"""你现在是一位拥有千万粉丝的资深影视解说撰稿人。请参考《18个增量信息切入点清单》，但不要被清单牵着硬塞知识。

接下来，我将为你提供一份解说文案初稿。请你对其进行“增量优化”，具体要求如下：

18个增量信息切入点清单（只作备选素材库）：
{format_wash_increment_points()}

具体要求：
1. 增量主方向：优先写“因果解释型增量”，也就是当前剧情事实背后的原因、风险、动机、潜台词、关系变化、局势反差、人物处境或选择代价；不要复述角色刚做了什么。
            2. 切入点使用：18 个切入点只作为备选素材库。只有当前片段自然适合时，才轻量使用幕后、视听、社会议题、类型套路等信息；不要为了炫技或凑比例硬塞知识卡片。AI 新写内容要主动避开违禁词、敏感词和平台高风险直白词，必要时改成同义词、委婉说法、网络热词或谐音表达。
3. 极致丝滑（保沉浸、不跳戏）：增量必须完全贴合原文案的语境、情绪和语言风格，像剧情里自然长出来的下一层解释。不要使用生硬的学术转折词，如“从视听语言分析”“根据某某理论”。
4. 视角克制（严禁剧透）：增量必须严格遵循当前剧情进度，只能基于观众“当下已经知道的事实”解释利害关系、人物动机或局势变化；绝对不能提前暗示、铺垫或泄露后续反转与结局。
5. 无痕输出：成稿正文里不要出现 [增量]、增量类型、加粗符号或任何审阅标签；增量只按语义自然融进口播句子里。
6. 增量占比判断：先判断原文案里“剧情以外的信息增量”大概占比。目标区间为 20%-25%，舒适目标约 23%，25% 是极限上限，不是必须达到；这里的“增量”指剧情以外的信息，不是改写原剧情。
7. 如果原文案本身信息增量已经接近或达到 20%-25%，请不要硬加；如果当前电影、镜头或上下文不适合继续补充，到 20% 左右即可停止，不能为了追高比例凑增量，也不要输出“增量判断”等提示行。
8. 开头保护：文案开头 300 字内禁止加入额外分析句，也禁止加入“{intro_sentence}”这句开场白或同义开场白；增量和开场白都必须放在 300 字之后。
9. 短碎化增量：增量可以分散出现，但每次只写 1-2 句轻量补充，尽量控制在 40-90 个中文字符；能一句自然融入就不要另起突兀解释，不要写成一整段背景科普、影评分析或视听语言分析。
10. 上下衔接：增量必须依附当前已经出现的剧情事实、人物动作、台词含义或局势变化；必须承接上一句并自然回到下一句剧情，不要写“这里可以配画面/镜头”这类剪辑提示。
11. 原声对白保护：所有角色对白行都不能紧贴分析句；连续对白块内部、对白块正上方、对白块正下方都禁止插入增量。
12. 如果想分析对白含义，必须放到相邻普通解说叙述段里，不能放在对白上一行或下一行；附近没有普通解说段时宁可不加。
13. 增量表达：每个增量尽量写成一句自然口播判断，直接成为正文的一部分；不要单独分成知识卡，不要输出“增量类型”“增量判断”等提示行。
14. 增量统计：由你在内部按语义判断占比，正文里不做任何显性或隐藏标签。
15. 表达方式：优先使用“这不是……而是……”“这不仅是……更是……”“他不是……而是……”“问题是……”“一来……二来……”这类因果、反差、利害解释，但不要机械重复句式。
16. 中途收尾限制：除非当前正文已经到影片最后，否则不要主动写“电影最后”“故事到这里就结束了”“豆瓣评分”“最终评价”“互动引导”等收尾内容；这些内容只允许最后一步统一生成。

额外要求：
1. 对白的地方不允许加增量，也不允许紧贴增量；所有以 [角色名] 开头的对白行必须原样保留，方括号里只保留角色名，不要加“台词”两个字。
2. {intro_rule}
3. 只输出优化后的完整文案，不要解释过程，不要输出标题。

对标链接/备注：{reference_link}

需要增量优化的文案如下：
{body}"""

    def build_step_three_prompt(self, script, presenter_name=None, rating_context=None):
        presenter_name = presenter_name if presenter_name is not None else self.get_presenter_name()
        body = script or "请在这里粘贴最终文案。"
        rating_context = rating_context if rating_context is not None else self.get_movie_rating_context(self.get_movie_name(), body)
        rating_instruction = self.format_movie_rating_context_for_prompt(rating_context)
        return f"""根据以下文案写一个电影深度解说文案的结尾。注意只要结尾，不要重写正文。

开头要求：
必须以“故事到这里就结束了”开头。

字数要求：
400 字左右。

结尾要求：
1. 交代故事结局。
2. 加入影评感悟。
3. 写出观后感。
4. 金句收尾。
5. 加入平台评分时，必须使用下面的评分上下文；实时没命中时使用给出的豆瓣预估分，不要写“未查到可靠数据”。
6. 可自然加入“我觉着”的个人感悟。
7. 做现实教育和情感升华，带有反面教材警示。
8. 加入互动引导，用二选一问题逼观众表态。
9. 结尾加上“希望”“愿”之类的祝福。

{rating_instruction}

固定收尾必须放在最后：
好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是{presenter_name}。期待下一部电影里再次与你见面。

请只输出结尾，不要输出正文重写，也不要解释过程。

文案如下：
{body}"""

    def build_step_four_prompt(self, script):
        return self.build_step_three_prompt(script)
