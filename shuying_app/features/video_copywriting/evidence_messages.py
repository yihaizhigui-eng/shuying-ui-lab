# -*- coding: utf-8 -*-
"""Video copywriting batch recognition message construction."""

from __future__ import annotations

import math
from pathlib import Path

from shuying_app.features.video_copywriting import evidence_messages_config as _config
from shuying_app.features.video_copywriting.evidence_messages_config import (
    configure_video_copywriting_evidence_messages_dependencies,
    format_bucket_proxy_error_summary,
    get_ffmpeg_path,
    get_ffprobe_path,
    get_tos_module,
    get_video_copywriting_bucket_upload_workers,
    redact_ai_secret,
    save_bucket_proxy_settings,
)


def _dep(name):
    return _config.dep(name)


def __getattr__(name):
    if name in {
        "BUCKET_PROXY_RETRY_ATTEMPTS",
        "VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES",
        "VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM",
        "VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES",
        "VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT",
        "VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS",
        "VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES",
        "VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES",
        "VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO",
    }:
        return getattr(_config, name)
    raise AttributeError(name)


class VideoCopywritingEvidenceMessagesMixin:
    def build_video_copywriting_batch_recognition_messages(
        self,
        video_path,
        batch,
        clip_total,
        task_id=None,
        selected_model=None,
    ):
        batch = list(batch or [])
        indexes = [int(item.get("index", 0) or 0) for item in batch or []]
        has_story_bucket = any(str((item or {}).get("kind") or "") == "story_bucket" or str(((item or {}).get("clip") or {}).get("kind") or "") == "story_bucket" for item in batch or [])
        unit_name = "剧情桶" if has_story_bucket else "片段"
        if has_story_bucket:
            evidence_intro = (
                f"你正在执行影视视频智能解说证据整理。一次会给你多个{unit_name}，"
                f"每个{unit_name}都有独立的 videoBucket 小视频和同名 txt 伴随文本。\n"
                f"必须逐{unit_name}整理连续剧情，不允许串段、跳段、跨场景拼对白。\n\n"
            )
            evidence_rules = (
                f"1. 每个{unit_name}内部按全片时间顺序输出多行剧情事件，时间必须使用全片时间。\n"
                "2. 视频画面和声音是主证据，txt 只作为同桶伴随文本参考。\n"
                "3. 每行格式：[时间] 剧情事件 | 可剪辑画面锚点 | 连续对白/声音\n"
                "   - 剧情事件：写清人物目的、关系变化、冲突推进，不写成摄影术语清单。\n"
                "   - 画面锚点：只保留剪辑必须找得到的场景、动作、道具，不堆服装颜色和无关细枝末节。\n"
                "   - 对白：必须来自当前时间段字幕/ASR/视频声音，按出现顺序连续摘取；没有连续对白就写【无关键对白】。\n"
                "4. 对白中能确认角色名时写[角色名]台词；不能确认时用稳定人物称呼，但不要跨时间段拼接成一句。\n"
                "5. 时间颗粒度：普通场景每8-15秒一行，关键冲突/对峙可每4-8秒一行；每行都要能对应一段可剪辑画面。\n"
                "6. 不要输出置信度、叙事作用、结构卡、OCR策略、解释说明、总结寒暄；不要把识别结果写成最终解说稿。\n"
                f"7. 返回的编号必须和本批次{unit_name}编号完全一致，不能少编号，不能多编号。\n\n"
                "示例(参考述影证据粒度):\n"
                "[0.0s -> 9.0s] 女人收拾东西要离开，男人进门发现关系已经失控 | 行李被合上、男人拦住去路 | [男人]干什么啊\n"
                "[10.0s -> 18.0s] 男人想挽留，女人直接把矛盾摊开，关系彻底绷紧 | 女人挣脱、两人隔着客厅对峙 | [女人]又是一身酒气"
            )
        else:
            evidence_intro = (
                f"你正在执行影视视频智能解说证据整理。一次会给你多个{unit_name}，必须逐{unit_name}整理连续剧情，不允许串段。\n"
                "\n"
            )
            evidence_rules = (
                f"1. 每个{unit_name}内部按全片时间顺序输出多行剧情事件，时间必须使用全片时间。\n"
                "2. 每行格式：[时间] 剧情事件 | 可剪辑画面锚点 | 连续对白/声音\n"
                "3. 对白中能确认角色名时写[角色名]台词；不能确认时用稳定人物称呼，不能跨时间段拼接。\n"
                "4. 时间颗粒度:普通场景每8-15秒一行，关键冲突/对峙可每4-8秒一行。\n"
                "5. 不要输出置信度、叙事作用、结构卡、OCR策略、解释说明、总结寒暄。\n"
                f"6. 返回的编号必须和本批次{unit_name}编号完全一致，不能少编号，不能多编号。\n\n"
                "示例(参考述影证据粒度):\n"
                "[0.0s -> 9.0s] 女人收拾东西要离开，男人进门发现关系已经失控 | 行李被合上、男人拦住去路 | [男人]干什么啊\n"
                "[10.0s -> 18.0s] 男人想挽留，女人直接把矛盾摊开，关系彻底绷紧 | 女人挣脱、两人隔着客厅对峙 | [女人]又是一身酒气"
            )
        content = [
            {
                "type": "text",
                "text": (
                    evidence_intro
                    + "输出格式必须严格使用下面的片段标记，且每个输入编号都必须返回一个结果：\n"
                    "<<<CLIP:编号>>>\n"
                    "[MM:SS -> MM:SS] 剧情事件 | 可剪辑画面锚点 | 连续对白/声音\n"
                    "<<<END_CLIP:编号>>>\n\n"
                    f"本批次{unit_name}编号：{', '.join(str(index) for index in indexes)}\n"
                    f"视频文件名：{Path(video_path).name}\n\n"
                    "要求：\n"
                    f"{evidence_rules}"
                ),
            }
        ]
        for item in batch or []:
            index = int(item.get("index", 0) or 0)
            clip = item.get("clip") or {}
            disable_image_payloads = bool((item or {}).get("_ai_disable_image_payloads"))
            disable_video_payloads = bool((item or {}).get("_ai_disable_video_payloads"))
            start = float(clip.get("start_time", 0.0) or 0.0)
            end = float(clip.get("end_time", start) or start)
            clip_seconds = max(end - start, 1.0)
            if has_story_bucket:
                expected_lines = max(20, min(40, int(math.ceil(clip_seconds / 7.0))))
            else:
                expected_lines = max(24, min(96, int(math.ceil(clip_seconds / 0.55))))
            if has_story_bucket and not list(item.get("frame_infos") or []):
                source_payloads = list(item.get("source_clip_payloads") or [])
                if source_payloads:
                    recovered_frames = self.select_video_copywriting_story_bucket_frames(
                        source_payloads,
                        start,
                        end,
                    )
                    if recovered_frames:
                        item["frame_infos"] = recovered_frames
            story_bucket_video_url = ""
            if not disable_video_payloads:
                story_bucket_video_url = self.get_video_copywriting_story_bucket_video_url(
                    item,
                    task_id=task_id,
                    model=selected_model,
                )
            local_story_video_payloads = []
            if (
                not disable_video_payloads
                and not story_bucket_video_url
                and has_story_bucket
                and self.video_copywriting_model_supports_story_bucket_video_url(selected_model)
            ):
                local_story_video_payloads = self.build_video_copywriting_story_bucket_local_video_payloads(
                    video_path,
                    item,
                    task_id=task_id,
                )
            has_video_payload = bool(story_bucket_video_url or local_story_video_payloads)
            if disable_image_payloads:
                request_frame_infos = []
            elif has_story_bucket:
                if has_video_payload:
                    video_anchor_limit = self.get_video_copywriting_env_int(
                        "SHUYING_STORY_BUCKET_VIDEO_ANCHOR_FRAMES",
                        0,
                        0,
                        _config.VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT,
                    )
                    request_frame_infos = (
                        self.limit_video_copywriting_ai_request_frames(
                            item,
                            limit=video_anchor_limit,
                        )
                        if video_anchor_limit > 0
                        else []
                    )
                else:
                    request_frame_infos = self.limit_video_copywriting_ai_request_frames(item)
            elif has_video_payload:
                request_frame_limit = self.get_video_copywriting_ai_request_frame_limit(item)
                video_anchor_limit = self.get_video_copywriting_env_int(
                    "SHUYING_STORY_BUCKET_VIDEO_ANCHOR_FRAMES",
                    0,
                    0,
                    _config.VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT,
                )
                request_frame_infos = (
                    self.limit_video_copywriting_ai_request_frames(
                        item,
                        limit=min(request_frame_limit, video_anchor_limit),
                    )
                    if video_anchor_limit > 0
                    else []
                )
            else:
                request_frame_infos = self.limit_video_copywriting_ai_request_frames(item)
            if has_story_bucket:
                video_bucket_text_limit = 6200
                subtitle_text_limit = 5200
                audio_text_limit = 3800
            else:
                subtitle_text_limit = 3200
                audio_text_limit = 3800
                video_bucket_text_limit = 2200
            if story_bucket_video_url:
                video_evidence_text = f"\n剧情桶视频证据：{story_bucket_video_url}\n"
            elif local_story_video_payloads:
                local_path = self.get_video_copywriting_story_bucket_local_video_path(item)
                part_count = len(local_story_video_payloads)
                video_evidence_text = f"\n剧情桶视频证据：本地 videoBucket 完整直传（{local_path.name if local_path else 'videoBucket'}，共 {part_count} 个视频载荷）\n"
            elif disable_video_payloads and has_story_bucket:
                video_evidence_text = "\n剧情桶视频载荷本轮已切换为关键帧兜底；请以结构时间线、同桶 txt、ASR 和后续代表帧为准。\n"
            else:
                video_evidence_text = ""
            video_bucket_prompt = self.limit_video_copywriting_text_for_ai_request(
                item.get("video_bucket_text"),
                video_bucket_text_limit,
            )
            video_bucket_text = f"视频桶txt证据：\n{video_bucket_prompt}\n\n" if video_bucket_prompt else ""
            if has_story_bucket:
                audio_info = item.get("audio_info") if isinstance(item.get("audio_info"), dict) else {}
                audio_status = str(audio_info.get("status") or "").strip()
                static_scene_retry_text = ""
                if item.get("_ai_static_scene_retry"):
                    retry_reason = str(item.get("_ai_static_scene_retry_reason") or "repeated_visual_content").strip()
                    static_scene_retry_text = (
                        "固定场景推进复识别（高优先级，识别层专用）：\n"
                        f"上一轮质量门禁发现 {retry_reason}。本轮不要把同一房间、同一桌面、同一走廊反复写成相同画面。\n"
                        "如果镜头机位固定，也必须按时间提取推进点：人物动作变化、对白信息变化、人物关系变化、情绪变化、关键道具变化、站位变化、进出场变化。\n"
                        "每行都要有新的可剪辑信息；固定镜头可以重复写环境，但动作/对白/情绪/目的至少推进一项。\n"
                        "不要删减证据，不要跳过长对话，不要把长对话概括成一句总结。\n\n"
                    )
                subtitle_prompt = self.limit_video_copywriting_text_for_ai_request(
                    item.get("subtitle_text"),
                    subtitle_text_limit,
                )
                subtitle_text = (
                    f"字幕/SRT 对白校对证据（高优先级，用于核对人物关系和对白顺序）：\n{subtitle_prompt}\n\n"
                    if subtitle_prompt
                    else ""
                )
                audio_prompt = self.limit_video_copywriting_text_for_ai_request(item.get("audio_text"), audio_text_limit)
                audio_text = (
                    f"音频 ASR 伴随证据（只用于核对白，画面仍以视频为准，{audio_status or '未启用'}）：\n{audio_prompt}\n\n"
                    if audio_prompt
                    else ""
                )
                structure_prompt = self.format_video_copywriting_story_structure_card_for_prompt(
                    item.get("structure_card"),
                    limit=3200,
                )
                event_nodes_prompt = self.format_video_copywriting_event_nodes_for_prompt(
                    item.get("event_nodes"),
                    limit=6200,
                )
                local_structure_text = ""
                if structure_prompt:
                    local_structure_text += (
                        "LOCAL STRUCTURE CARD (high priority, keep story order and dialogue attribution):\n"
                        f"{structure_prompt}\n\n"
                    )
                if event_nodes_prompt:
                    local_structure_text += (
                        "LOCAL EVENT TIMELINE (high priority, do not skip or reorder these nodes):\n"
                        f"{event_nodes_prompt}\n\n"
                    )
                video_bucket_text = (
                    "视频桶txt伴随证据（时间为当前小视频内相对时间；最终输出必须换算为全片时间）：\n"
                    f"{video_bucket_prompt or '未生成同桶txt伴随文本，请以视频画面和声音为准。'}\n\n"
                )
                item_prompt_text = (
                    f"\n<<<INPUT_CLIP:{index}>>>\n"
                    f"当前{unit_name}：{index}/{clip_total}\n"
                    f"{unit_name}全片范围：{self.format_video_copywriting_time(start)} -> {self.format_video_copywriting_time(end)}\n"
                    f"建议输出约 {expected_lines} 行，宁可多写剧情推进点，也不要漏掉关键动作、字幕、音频对白或关键物件。\n\n"
                    f"{video_evidence_text}"
                    f"{static_scene_retry_text}"
                    f"{local_structure_text}"
                    f"{video_bucket_text}"
                    f"{subtitle_text}"
                    f"{audio_text}"
                )
            else:
                scene_text = self.format_video_copywriting_scene_ranges(clip.get("scenes", []), limit=1300)
                audio_info = item.get("audio_info") if isinstance(item.get("audio_info"), dict) else {}
                audio_status = str(audio_info.get("status") or "").strip()
                subtitle_prompt = self.limit_video_copywriting_text_for_ai_request(item.get("subtitle_text"), subtitle_text_limit)
                audio_prompt = self.limit_video_copywriting_text_for_ai_request(item.get("audio_text"), audio_text_limit)
                item_prompt_text = (
                    f"\n<<<INPUT_CLIP:{index}>>>\n"
                    f"当前{unit_name}：{index}/{clip_total}\n"
                    f"{unit_name}范围：{self.format_video_copywriting_time(start)} -> {self.format_video_copywriting_time(end)}\n"
                    f"建议输出约 {expected_lines} 行，宁可多写剧情推进点，也不要漏掉关键动作、字幕、音频对白或关键物件。\n\n"
                    f"{video_evidence_text}"
                    f"{video_bucket_text}"
                    f"分镜时间点：\n{scene_text or '未取得分镜，只能按抽样画面识别。'}\n\n"
                    f"对白文字校对（OCR/COR 最低权重）：\n{subtitle_prompt or '未读取到字幕校对证据。'}\n\n"
                    f"音频 ASR 证据（优先核对对白，{audio_status or '未启用'}）：\n{audio_prompt or '未读取到音频对白证据。'}"
                )
            content.append(
                {
                    "type": "text",
                    "text": item_prompt_text,
                }
            )
            if story_bucket_video_url:
                content.append({"type": "video_url", "video_url": {"url": story_bucket_video_url}})
            elif local_story_video_payloads:
                for local_story_video_payload in local_story_video_payloads:
                    content.append(local_story_video_payload)
            frame_text_infos = []
            if disable_image_payloads:
                frame_text_infos = self.limit_video_copywriting_ai_request_frames(
                    item,
                    limit=12 if has_story_bucket else 8,
                )
                if frame_text_infos:
                    content.append(
                        {
                            "type": "text",
                            "text": "本轮已切换为无图结构化证据：以下只提供代表帧时间、镜头差异和本地视觉特征文本，不发送图片本体。",
                        }
                    )
            previous_time = None
            for frame_index, info in enumerate(frame_text_infos or request_frame_infos, 1):
                frame_path = Path(info.get("path"))
                current_time = float(info.get("time", 0.0) or 0.0)
                delta_text = "首帧" if previous_time is None else f"距上一帧 {max(current_time - previous_time, 0.0):.2f}s"
                previous_time = current_time
                reason = str(info.get("reason") or "密集补帧")
                priority = int(info.get("priority", 1) or 1)
                visual_parts = []
                if info.get("visual_cluster"):
                    visual_parts.append(f"视觉簇{info.get('visual_cluster')}")
                if info.get("visual_delta") is not None:
                    visual_parts.append(f"相邻差异{float(info.get('visual_delta') or 0.0):.3f}")
                if info.get("visual_duplicate"):
                    visual_parts.append("近重复帧")
                if info.get("visual_reason"):
                    visual_parts.append(str(info.get("visual_reason")))
                if info.get("semantic_backend"):
                    visual_parts.append(f"本地视觉模型 {info.get('semantic_backend')}")
                if info.get("semantic_face_count"):
                    visual_parts.append(f"人脸数{int(info.get('semantic_face_count') or 0)}")
                visual_text = f"，本地视觉特征：{' / '.join(visual_parts)}" if visual_parts else ""
                content.append(
                    {
                        "type": "text",
                        "text": (
                            f"片段 {index} 画面 {frame_index}，全片时间 {self.format_video_copywriting_time(current_time)}，"
                            f"{delta_text}，证据类型：{reason}，优先级：{priority}{visual_text}："
                        ),
                    }
                )
                if disable_image_payloads:
                    continue
                image_payload = self.build_video_copywriting_frame_image_payload(frame_path, info)
                if image_payload:
                    content.append(image_payload)
            content.append({"type": "text", "text": f"<<<END_INPUT_CLIP:{index}>>>"})
        return [
            {
                "role": "system",
                "content": (
                    "你是专业影视剧情证据整理助手。你必须按片段标记输出，不漏片段、不串片段，不跨场景拼对白，不输出说明性文字。"
                ),
            },
            {"role": "user", "content": content},
        ]
