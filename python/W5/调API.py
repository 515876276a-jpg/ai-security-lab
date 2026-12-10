"""W5 比价：读取比价提示词.md，循环调用 DeepSeek 三条并打印 usage。

用法：
    python 调API.py              # 真实调用（会消耗 token，需先设好密钥）
    python 调API.py --dry-run    # 只校验提示词解析，不发请求（不产生费用）

usage 只打印到终端，不写入比价表；表里的数据由调用者按终端输出手工填写，
避免脚本把「没跑过」的结果伪装成「真实 usage」。
"""

import json
import os
import re
import sys
from pathlib import Path

PROMPT_FILE = Path(__file__).with_name("比价提示词.md")
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


def get_key():
    """优先读环境变量，Windows 下回退到用户级注册表，避免把密钥写进代码。"""
    key = os.environ.get("DEEPSEEK_API_KEY")
    if key:
        return key
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as reg:
            return winreg.QueryValueEx(reg, "DEEPSEEK_API_KEY")[0]
    raise RuntimeError("未找到 DEEPSEEK_API_KEY，请先设置环境变量。")


def load_prompts(path=PROMPT_FILE):
    """从比价提示词.md 读出 [(编号, 提示词), ...]，按 T1/T2/T3 顺序。"""
    text = Path(path).read_text(encoding="utf-8")
    prompts = re.findall(r"^- \*\*(T\d)[^*]*\*\*：(.+)$", text, flags=re.MULTILINE)
    return [(tag, body.strip()) for tag, body in prompts]


def call_api(key, tag, prompt, model="deepseek-flash", timeout=60):
    """发一条 chat/completions 请求；返回 (状态码, usage, 回答首行)。

    这是 W8 接口服务要复用的调用入口，保持「只发请求、只返回原始数据」，
    不在这里做比价、不写文件，方便上层决定如何记录。
    requests 延迟到此处导入，让 --dry-run 在不装依赖的环境里也能校验解析。
    """
    import requests

    resp = requests.post(
        DEEPSEEK_URL,
        headers={"Authorization": "Bearer " + key},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=timeout,
    )
    data = resp.json()
    answer = data["choices"][0]["message"]["content"]
    return resp.status_code, data.get("usage", {}), answer.splitlines()[0]


def main():
    dry_run = "--dry-run" in sys.argv
    prompts = load_prompts()
    if not prompts:
        raise SystemExit("没有读到提示词，请检查 比价提示词.md 的格式（形如 '- **T1**：...'）。")

    for tag, prompt in prompts:
        if dry_run:
            print(f"[dry-run] {tag} ({len(prompt)} 字)：{prompt}")
            continue
        key = get_key()
        status, usage, first_line = call_api(key, tag, prompt)
        print(f"{tag}  HTTP {status}")
        print("  answer:", first_line)
        print("  usage :", json.dumps(usage, ensure_ascii=False))

    if dry_run:
        print(f"共 {len(prompts)} 条，未发送任何请求。")
    else:
        print("\n把上面的 usage 抄进 比价表.md 对应行，再按口径说明里的公式算实付。")


if __name__ == "__main__":
    main()
