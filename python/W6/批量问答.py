"""W6 批量问答：读 问题清单.md 逐条调用大模型。

版本：
    python 批量问答.py --v1 --dry-run     # v1 预览：只解析问题，不调用（不花钱）
    python 批量问答.py --v1               # v1：循环逐条调用，只打印 content，条目间 sleep(1)
    python 批量问答.py --v2               # v2：在 v1 基础上把结果落文件（json.dumps）
    python 批量问答.py --v3               # v3：在 v2 基础上追加一轮 assistant + 新 user，验证多轮

复用 W5/调API.py 的 get_key 与 DEEPSEEK_URL，密钥不进代码。
真实回答不预置：本脚本不内置任何模型输出，问答结果由调用时真实生成。
"""

import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "W5"))
from 调API import DEEPSEEK_URL, get_key  # noqa: E402  复用 W5 的密钥读取与端点

QUESTION_FILE = HERE / "问题清单.md"
RESULT_FILE = HERE / "问答结果.md"
MODEL = "deepseek-flash"


def load_questions(path=QUESTION_FILE):
    """从问题清单.md 读出 [(编号, 问题), ...]，匹配表格里的 Q01–Q10 行。"""
    text = Path(path).read_text(encoding="utf-8")
    rows = re.findall(r"^\| (Q\d+) \| [^|]+ \| ([^|]+?) \|$", text, flags=re.MULTILINE)
    return [(tag, body.strip()) for tag, body in rows]


def ask(messages, key=None, model=MODEL, timeout=60):
    """发一条 chat/completions，messages 为完整对话列表。

    返回 dict：answer / prompt_tokens / completion_tokens / reasoning_content。
    W8 接口服务复用这个函数。
    """
    import requests

    key = key or get_key()
    resp = requests.post(
        DEEPSEEK_URL,
        headers={"Authorization": "Bearer " + key},
        json={"model": model, "messages": messages, "stream": False},
        timeout=timeout,
    )
    data = resp.json()
    msg = data["choices"][0]["message"]
    usage = data.get("usage", {})
    return {
        "answer": msg.get("content", ""),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "reasoning_content": msg.get("reasoning_content"),  # 模型没有则为 None
    }


def make_record(tag, question, result):
    """把一次调用结果整理成逐条记录（v2/v3 落文件用）。"""
    return {
        "编号": tag,
        "问题": question, 
        "回答": result["answer"],
        "prompt_tokens": result["prompt_tokens"],
        "completion_tokens": result["completion_tokens"],
        "有无 reasoning_content": bool(result["reasoning_content"]),
    }


def run(version, dry_run, questions, key=None):
    """按版本执行；dry_run 时只解析、不发请求。"""
    if dry_run:
        for tag, body in questions:
            print(f"[dry-run] {tag}：{body}")
        print(f"共 {len(questions)} 条，未发送任何请求。版本 v{version} 的调用流程已跳过。")
        return

    records = []
    for tag, body in questions:
        messages = [{"role": "user", "content": body}]
        first = ask(messages, key)
        if version == 1:
            print(f"[{tag}] {first['answer']}")
            time.sleep(1)
            continue

        record = make_record(tag, body, first)
        if version >= 3:
            # 追加一轮 assistant（用第一条回答）与新 user，验证上下文是否生效
            messages.append({"role": "assistant", "content": first["answer"]})
            messages.append({"role": "user", "content": "接着上面的回答，再举一个例子。"})
            follow = ask(messages, key)
            record["追问回答"] = follow["answer"]
            record["追问 prompt_tokens"] = follow["prompt_tokens"]
            record["追问 completion_tokens"] = follow["completion_tokens"]
        records.append(record)
        print(f"[{tag}] 已记录" + ("（含多轮追问）" if version >= 3 else ""))
        time.sleep(1)

    if records:
        lines = [json.dumps(r, ensure_ascii=False) for r in records]
        RESULT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"结果已写入 {RESULT_FILE.name}，共 {len(records)} 条。")


def main():
    args = sys.argv[1:]
    version = 3 if "--v3" in args else 2 if "--v2" in args else 1
    dry_run = "--dry-run" in args
    questions = load_questions()
    if not questions:
        raise SystemExit("没有读到问题，请检查 问题清单.md 的表格格式。")
    run(version, dry_run, questions)


if __name__ == "__main__":
    main()
