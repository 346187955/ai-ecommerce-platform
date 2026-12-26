"""AI 服务抽象层：支持 OpenAI 兼容 LLM / 生图 API，未配置密钥时自动进入演示模式。"""
from __future__ import annotations

import hashlib
import html
import json
import random
import re
import time
from typing import Any

import httpx

from .. import models
from ..config import settings
from ..database import SessionLocal

STYLE_TONES = {
    "专业": "以参数、材质与场景为核心，简洁理性",
    "活泼": "口语化、有网感、带情绪价值",
    "高端": "强调质感、设计语言与生活方式",
    "促销": "突出折扣、限时利益点与紧迫感",
}


def _record(task_type: str, provider: str, inp: dict, out: dict, started: float, user_id: int | None = None, status: str = "success", error: str = "") -> None:
    try:
        with SessionLocal() as db:
            db.add(models.AITask(
                task_type=task_type, status=status, provider=provider,
                input_json=json.dumps(inp, ensure_ascii=False, default=str),
                output_json=json.dumps(out, ensure_ascii=False, default=str),
                error=error[:480], created_by=user_id,
                duration_ms=int((time.perf_counter() - started) * 1000),
            ))
            db.commit()
    except Exception:
        pass


def _call_llm(system: str, user: str) -> dict | None:
    if not settings.llm_enabled:
        return None
    try:
        resp = httpx.post(
            f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": settings.LLM_MODEL,
                "temperature": 0.7,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
            timeout=25.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception:
        return None


def generate_copywriting(payload: dict[str, Any], user_id: int | None = None) -> dict[str, Any]:
    """AI 商品文案生成：标题、副标题、卖点、详情、标签与 SEO 关键词。"""
    started = time.perf_counter()
    keywords = str(payload.get("keywords") or payload.get("title") or "智能好物").strip()
    style = str(payload.get("style") or "专业")
    audience = str(payload.get("audience") or "都市年轻消费者")
    category = str(payload.get("category") or "精选好物")

    system = (
        "你是资深电商商品运营与文案策划，精通淘宝、抖音、天猫爆款文案。"
        "请严格返回 JSON 对象，字段包括：title(≤30字)、subtitle(≤40字)、"
        "selling_points(3-5条数组)、description(120字左右)、hashtags(4-6个数组)、"
        "seo_keywords(5-8个数组)。所有内容使用简体中文。"
    )
    user = f"商品关键词：{keywords}；类目：{category}；文案风格：{style}（{STYLE_TONES.get(style, '')}）；目标人群：{audience}。"
    data = _call_llm(system, user)
    provider = "llm" if data else "demo"

    if not data:
        rng = random.Random(hashlib.md5(f"{keywords}{style}".encode()).hexdigest())
        prefix = rng.choice(["星选", "焕新", "轻奢", "智享", "优选"])
        title = f"{prefix}{keywords[:16]} {rng.choice(['Pro', '旗舰版', '升级款', '礼盒装'])}"
        subtitle = {
            "专业": f"{keywords} · 精工品质与实测性能，为{audience}打造",
            "活泼": f"挖到宝了！{keywords}真的太好用了，{audience}闭眼冲",
            "高端": f"以匠心重塑{keywords}，属于{audience}的质感之选",
            "促销": f"限时直降！{keywords}爆款返场，手慢无",
        }.get(style, f"{keywords} · 品质之选")
        selling_points = [
            f"核心亮点：围绕「{keywords}」深度优化，日常体验更出色",
            f"场景适配：专为{audience}的真实使用习惯设计",
            "严苛品控：多道工序检测，售后无忧保障",
            f"高性价比：{category}同价位段竞争力之选",
        ]
        description = (
            f"{title}聚焦「{keywords}」，从材质、工艺到体验细节层层打磨，"
            f"兼顾实用性与美学表达。无论通勤、居家还是送礼，都能为{audience}带来恰到好处的品质感。"
            "支持多平台库存实时同步，现货速发，7 天无理由退换。"
        )
        data = {
            "title": title,
            "subtitle": subtitle,
            "selling_points": selling_points,
            "description": description,
            "hashtags": [f"#{keywords}", f"#{category}", "#好物推荐", "#AI选品", "#品质生活"],
            "seo_keywords": [keywords, category, "新品", "爆款", "旗舰", "包邮", "正品"],
        }
    data["provider"] = provider
    data["style"] = style
    _record("copywriting", provider, payload, data, started, user_id)
    return data


def generate_image(payload: dict[str, Any], user_id: int | None = None) -> dict[str, Any]:
    """AI 生图：配置 IMAGE_API_KEY 时调用兼容接口，否则生成可访问的 SVG 商品主图。"""
    started = time.perf_counter()
    prompt = str(payload.get("prompt") or payload.get("title") or "简约科技商品主图").strip()
    style = str(payload.get("style") or "商业摄影")
    seed = str(payload.get("seed") or hashlib.md5(f"{prompt}{style}".encode()).hexdigest()[:12])

    if settings.image_api_enabled:
        try:
            resp = httpx.post(
                f"{settings.IMAGE_BASE_URL.rstrip('/')}/images/generations",
                headers={"Authorization": f"Bearer {settings.IMAGE_API_KEY}"},
                json={"model": settings.IMAGE_MODEL, "prompt": f"{prompt}，{style}，电商商品主图，高清", "n": 1, "size": "1024x1024"},
                timeout=40.0,
            )
            resp.raise_for_status()
            url = resp.json()["data"][0]["url"]
            data = {"image_url": url, "prompt": prompt, "style": style, "seed": seed, "provider": "image_api"}
            _record("image", "image_api", payload, data, started, user_id)
            return data
        except Exception as exc:
            error = str(exc)[:200]
    else:
        error = ""

    data = {
        "image_url": f"/api/ai/cover/{seed}.svg?title={prompt[:20]}",
        "prompt": prompt,
        "style": style,
        "seed": seed,
        "provider": "demo_svg",
        "note": "演示模式生成矢量主图；配置 IMAGE_API_KEY 后自动切换真实 AI 生图模型",
    }
    _record("image", "demo_svg", payload, data, started, user_id, error=error)
    return data


def analyze_image(payload: dict[str, Any], user_id: int | None = None) -> dict[str, Any]:
    """多模态商品图分析（类目识别、属性提取、标签与定价建议）。"""
    started = time.perf_counter()
    description = str(payload.get("description") or payload.get("prompt") or payload.get("image_url") or "商品图片").strip()
    system = (
        "你是电商多模态商品理解引擎。根据输入描述返回 JSON："
        "category(类目)、tags(标签数组)、attributes(属性对象)、"
        "suggested_price_range(价格区间字符串)、confidence(0-1数值)、summary(一句话总结)。"
    )
    data = _call_llm(system, f"分析该商品图片并给出上架建议：{description}")
    provider = "llm" if data else "demo"

    if not data:
        rules = [
            ("耳机", "数码电子", ["降噪", "蓝牙", "音频"], {"连接方式": "蓝牙 5.4", "续航": "约 40 小时"}, "¥399 - ¥1299"),
            ("咖啡", "食品生鲜", ["咖啡", "饮品", "礼盒"], {"规格": "礼盒装", "保质期": "12 个月"}, "¥59 - ¥199"),
            ("灯", "智能家居", ["氛围灯", "智能控制"], {"色温": "2700K-6500K", "控制": "App/语音"}, "¥129 - ¥399"),
            ("包", "服饰鞋包", ["箱包", "通勤"], {"材质": "环保皮质", "容量": "大容量"}, "¥149 - ¥599"),
            ("精华", "美妆个护", ["护肤", "精华"], {"容量": "30ml", "肤质": "全肤质"}, "¥159 - ¥399"),
        ]
        category, tags, attrs, price_range = "精选好物", ["AI识别", "新品"], {"品类": "综合"}, "¥99 - ¥499"
        for kw, cat, t, a, p in rules:
            if kw in description:
                category, tags, attrs, price_range = cat, t, a, p
                break
        rng = random.Random(hashlib.md5(description.encode()).hexdigest())
        data = {
            "category": category,
            "tags": tags + ["高清主图", "适合上架"],
            "attributes": attrs,
            "suggested_price_range": price_range,
            "confidence": round(rng.uniform(0.86, 0.97), 2),
            "summary": f"识别为「{category}」类商品，建议主图突出核心卖点并使用 {price_range} 定价带测试转化。",
        }
    data["provider"] = provider
    _record("analyze", provider, payload, data, started, user_id)
    return data


def render_cover_svg(seed: str, title: str = "") -> str:
    """生成美观的商品主图 SVG（演示模式 AI 生图结果）。"""
    digest = hashlib.md5(seed.encode("utf-8")).digest()
    palettes = [
        ("#EEF2FF", "#C7D2FE", "#4F46E5"),
        ("#ECFDF5", "#A7F3D0", "#059669"),
        ("#FFF7ED", "#FED7AA", "#EA580C"),
        ("#FDF2F8", "#FBCFE8", "#DB2777"),
        ("#F0F9FF", "#BAE6FD", "#0284C7"),
        ("#FAF5FF", "#E9D5FF", "#9333EA"),
    ]
    bg, mid, accent = palettes[digest[0] % len(palettes)]
    rng = random.Random(digest[1:])
    shapes = []
    for i in range(6):
        cx = 120 + rng.randint(-50, 320)
        cy = 100 + rng.randint(-40, 210)
        r = rng.randint(24, 90)
        op = round(rng.uniform(0.12, 0.35), 2)
        shapes.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{accent}" opacity="{op}"/>')
    label = html.escape((title or seed)[:16])
    initials = html.escape((title or seed)[:2].upper())
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 360" width="480" height="360">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/><stop offset="100%" stop-color="{mid}"/>
    </linearGradient>
    <linearGradient id="card" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.92"/><stop offset="100%" stop-color="#ffffff" stop-opacity="0.55"/>
    </linearGradient>
    <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="14" stdDeviation="16" flood-color="{accent}" flood-opacity="0.18"/>
    </filter>
  </defs>
  <rect width="480" height="360" fill="url(#g)"/>
  {''.join(shapes)}
  <rect x="92" y="62" width="296" height="236" rx="28" fill="url(#card)" filter="url(#shadow)"/>
  <circle cx="240" cy="152" r="56" fill="{accent}" opacity="0.12"/>
  <rect x="206" y="118" width="68" height="68" rx="18" fill="{accent}" opacity="0.9"/>
  <text x="240" y="162" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="26" font-weight="700" fill="#ffffff">{initials}</text>
  <text x="240" y="226" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="18" font-weight="600" fill="#1F2937">{label}</text>
  <text x="240" y="256" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#6B7280">AI GENERATED · E-COMMERCE STUDIO</text>
</svg>'''
