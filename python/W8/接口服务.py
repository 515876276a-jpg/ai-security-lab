"""W8 接口服务：Flask 包一层大模型问答。

v1：POST /chat  收 {"q": "..."} 返回 {"answer": "..."}
v2：GET  /health 返回 200；模型调用 20 秒超时；出错返回 JSON 而不是 500 页面。

复用：W6/批量问答.py 的 ask()、W5 的密钥（ask 内部走 get_key）。
启动：pip install flask && python 接口服务.py     （默认 127.0.0.1:5000）
"""

import sys
from pathlib import Path

from flask import Flask, jsonify, request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "W6"))
from 批量问答 import ask  # noqa: E402  复用 W6 的调用入口

app = Flask(__name__)
TIMEOUT = 20  # 模型调用超时（秒），v2 新增


@app.route("/health", methods=["GET"])
def health():
    """v2：健康检查，返回 200 和固定 JSON，不碰模型。"""
    return jsonify({"status": "ok"}), 200


@app.route("/chat", methods=["POST"])
def chat():
    """v1：收 {"q": "..."}，返回 {"answer": "..."}。"""
    data = request.get_json(silent=True) or {}
    q = data.get("q")
    if not isinstance(q, str) or not q.strip():
        return jsonify({"error": "请求体需要非空字符串字段 q"}), 400
    result = ask([{"role": "user", "content": q}], timeout=TIMEOUT)
    return jsonify({"answer": result["answer"]})


@app.errorhandler(Exception)
def handle_error(err):
    """v2：任何未捕获异常都返回 JSON，避免 Flask 默认 500 HTML 页面。"""
    app.logger.exception("请求处理失败")
    return jsonify({"error": f"服务内部错误：{type(err).__name__}: {err}"}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
