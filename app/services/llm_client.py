# 大模型客户端:OpenAI 兼容协议接 DeepSeek
from openai import OpenAI

from app.config import settings

_client = None  # 懒加载的全局唯一客户端


def _get_client():
    """第一次调用时才创建客户端,避免导入模块就初始化/联网。"""
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
        )
    return _client


def chat(messages, temperature=0.3, json_mode=False):
    """调用大模型并返回回复文本。

    messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
    json_mode=True: 要求模型按 JSON 对象输出(供标签抽取、报告解析)
    """
    client = _get_client()

    kwargs = {
        "model": settings.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content
