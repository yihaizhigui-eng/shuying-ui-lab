# -*- coding: utf-8 -*-
"""Built-in commentary style presets."""

from __future__ import annotations

from pathlib import Path

from .app_config_paths import ASSETS_DIR

JIYING_STYLE_ASSET_ROOT = Path("H:/smartAutoCut")
JIYING_STYLE_IMAGE_DIR = ASSETS_DIR / "style_images"
JIYING_DEFAULT_COMMENTARY_REQUIREMENT = (
    "文案要求：用户本轮提示词优先。用户没有指定风格时，偏口语化表达，接地气点，不要使用排比句和总结内容。"
    "开头不要寒暄、不要自我介绍，优先用一句剧情入口衔接把观众带进故事，再进入具体动作。"
)
JIYING_COMMENTARY_STYLES = (
    {
        "id": "A_mod",
        "title": "口语化叙述(通用)",
        "description": "用更通俗易懂的解说风格来给视频进行解说",
        "type": "通用",
        "image": "/static/desktop/img/community_img/A_mod.jpg",
        "prompt": "",
    },
    {
        "id": "cjbkkt_mod",
        "title": "超级爆款(推荐短剧漫剧类)",
        "description": "（此模式请使用第三人称）采用贴近抖音、快手等平台热门短剧漫剧解说风格进行爆款开头解说。",
        "type": "短剧,漫剧,电影,电视剧",
        "image": "/static/desktop/img/community_img/cjbkkt.jpg",
        "prompt": "",
    },
    {
        "id": "cjbkkt2_mod",
        "title": "超级爆款2(推荐影视剧类)",
        "description": "（此模式请使用第三人称）采用电影化语言+强钩子结构的解说方式，争取能在3秒内抓住观众注意力。",
        "type": "短剧,漫剧,电影,电视剧",
        "image": "/static/desktop/img/community_img/cjbkkt2.jpg",
        "prompt": "",
    },
    {
        "id": "zxkt_mod",
        "title": "自选开头(通用)",
        "description": "自动寻找合适的片段作为开头，然后用巧妙的解说方式进行串联起来。",
        "type": "通用",
        "image": "/static/desktop/img/community_img/zxkt.jpg",
        "prompt": "",
    },
    {
        "id": "yprsj_mod",
        "title": "影评人视角(电影，电视剧)",
        "description": "影评人视角全面分析人物，画面，镜头，进行解说",
        "type": "通用",
        "image": "/static/desktop/img/community_img/yprsj.jpg",
        "prompt": "",
    },
    {
        "id": "yprsj2_mod",
        "title": "影评人视角2(电影，电视剧)",
        "description": "影评人视角全面分析人物，画面，镜头，进行解说",
        "type": "通用",
        "image": "/static/desktop/img/community_img/yprsj2.jpg",
        "prompt": "",
    },
    {
        "id": "gfys_mod",
        "title": "高分影视解说风(电影)",
        "description": "（视频名需电影名）解说节奏快、悬念足、语言通俗且极具吸引力",
        "type": "电影",
        "image": "/static/desktop/img/community_img/gfys.jpg",
        "prompt": "",
    },
    {
        "id": "rqsg_mod",
        "title": "人情世故(适用于电视剧，电影)",
        "description": "深谙人情世故的社会观察家",
        "type": "电影,电视剧",
        "image": "/static/desktop/img/community_img/rqsg.jpg",
        "prompt": "",
    },
    {
        "id": "rqsg2_mod",
        "title": "人情世故2(适用于电视剧，电影)",
        "description": "更专业的人情世故的社会观察家",
        "type": "电影,电视剧",
        "image": "/static/desktop/img/community_img/rqsg2.jpg",
        "prompt": "",
    },
    {
        "id": "ydskt_mod",
        "title": "引导式开头(通用)",
        "description": "结合整体剧情，构思如开头反问或直接切入客户痛点的引导文案，勾起客户想要看下去的欲望。",
        "type": "通用",
        "image": "/static/desktop/img/community_img/ydskt.jpg",
        "prompt": "",
    },
    {
        "id": "bkkt_mod",
        "title": "爆款开头(通用)",
        "description": "结合视频的剧情核心，自动选择一个片段作为钩子，同时构思一个深入人心的开头文案。",
        "type": "通用",
        "image": "/static/desktop/img/community_img/bkkt.jpg",
        "prompt": "",
    },
    {
        "id": "lhsc_mod",
        "title": "灵魂深处(深意影视剧更适用)",
        "description": "像一把精准的手术刀，能一刀切中故事的核心，剖析出最深层的人性洞察，给人以智力上的快感和震撼。",
        "type": "短剧,漫剧,电影,电视剧",
        "image": "/static/desktop/img/community_img/lhsc.jpg",
        "prompt": "",
    },
    {
        "id": "qcgn_mod",
        "title": "全程高能爆款(通用)",
        "description": "注意：解说紧凑，尽可能字数要求多点。全程高能，每几秒就制造一个爆点，让解说文案全程高能，一直冲击观众的心理。",
        "type": "通用",
        "image": "/static/desktop/img/community_img/qcgn.jpg",
        "prompt": "",
    },
    {
        "id": "xsxmf_mod",
        "title": "新小帅小美风(通用)",
        "description": "此模式只能第三人称。用“小帅/小美”等代号，进行讲述故事",
        "type": "短剧,漫剧,电影,电视剧",
        "image": "/static/desktop/img/community_img/xsxmf.jpg",
        "prompt": "",
    },
    {
        "id": "tcgxf_mod",
        "title": "白话高能风(通用)",
        "description": "用现代网络用语进行高能点评解说",
        "type": "通用",
        "image": "/static/desktop/img/community_img/tcgxf.jpg",
        "prompt": "",
    },
    {
        "id": "srfs_mod",
        "title": "深入解析反思",
        "description": "聚焦于电影的核心挖掘发人深省的问题或观点",
        "type": "电影",
        "image": "/static/desktop/img/community_img/srfs.png",
        "prompt": "",
    },
    {
        "id": "xyjsf_mod",
        "title": "搞笑惊悚风",
        "description": "使用搞笑口头禅和反转的叙事手法叙述悬疑惊悚视频。",
        "type": "电影",
        "image": "/static/desktop/img/community_img/xyjsf.jpg",
        "prompt": "",
    },
    {
        "id": "wqzyf_mod",
        "title": "温情治愈风",
        "description": "放慢节奏，聚焦情感，挖掘人性的温暖",
        "type": "电影,电视剧",
        "image": "/static/desktop/img/community_img/wqzyf.jpg",
        "prompt": "",
    },
    {
        "id": "tqmhyr_mod",
        "title": "台前幕后引入(适用于电影)",
        "description": "注意：文件名和电影名同名。ai会搜罗关于电影的信息，进行台前幕后的开场引入。",
        "type": "电影,电视剧",
        "image": "/static/desktop/img/community_img/tqmhyr.jpg",
        "prompt": "",
    },
    {
        "id": "xylz_mod",
        "title": "悬疑论证(悬疑电影专用)",
        "description": "注意：文件名和电影名同名。自行推理剧情逻辑，一点点深入剧情，举证自己的猜想，进行解说。",
        "type": "电影",
        "image": "/static/desktop/img/community_img/xylz.jpg",
        "prompt": "",
    },
    {
        "id": "wqgm_mod",
        "title": "温情共鸣(适用于剧情电影)",
        "description": "注意：文件名和电影名同名。理解剧情的深度意义，直戳观众内心深处的痛点，让观众对剧情有更深度的理解。",
        "type": "电影,电视剧",
        "image": "/static/desktop/img/community_img/wenqing.jpg",
        "prompt": "",
    },
    {
        "id": "wrzj_mod",
        "title": "围绕主角(更适用于人物传记)",
        "description": "专注于主角一人，进行深度解说。",
        "type": "电影,纪录片",
        "image": "/static/desktop/img/community_img/wrzj.jpg",
        "prompt": "",
    },
    {
        "id": "ymgx_mod",
        "title": "幽默搞笑(通用)",
        "description": "他会按照视频内容进行自行理解式的用幽默的口吻进行吐槽。",
        "type": "通用",
        "image": "/static/desktop/img/community_img/ymgx.jpg",
        "prompt": "",
    },
    {
        "id": "hsbd_mod",
        "title": "胡说八道(记录,科普或教程)",
        "description": "这个模式会让ai结合视频核心，进行一本正经的胡说八道，喜欢这个模式的可以尝试。",
        "type": "纪录片,体育赛事",
        "image": "/static/desktop/img/community_img/hsbd.jpg",
        "prompt": "",
    },
    {
        "id": "nxxff_mod",
        "title": "内心戏丰富(动物、萌娃或人物)",
        "description": "此模式一定要选择第一人称。结合整个视频剧情给视频主角配上搞笑的内心独白。",
        "type": "纪录片",
        "image": "/static/desktop/img/community_img/nxxff.jpg",
        "prompt": "",
    },
)
JIYING_DEFAULT_STYLE_ID = "A_mod"
