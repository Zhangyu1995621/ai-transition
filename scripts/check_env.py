"""W8 前自查：确认 .env 里的模型密钥不是占位值。

全程不打印密钥明文，只输出长度、后 4 位与结论。
用法（项目根、已激活 .venv）：

    .venv/Scripts/python.exe scripts/check_env.py

W2 阶段跑出「占位值」是预期结果：测试用 httpx.MockTransport，不联网、不需要真实 key。
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from pydantic import ValidationError  # noqa: E402
from src.config import Settings  # noqa: E402

# 典型占位值：全 x / 全 0 / 明显提示词 / 尖括号模板 / 过短
PLACEHOLDER = re.compile(
    r"^(?:sk-)?(?:[xX0*\-_]{6,}|your[_-]?\w*|replace\w*|change\w*|todo\w*|<[^>]+>)$",
    re.IGNORECASE,
)


def main() -> int:
    try:
        s = Settings()
    except ValidationError as e:
        print("FAIL 配置校验未通过：" + str(e).splitlines()[0])
        return 1

    key = s.openai_api_key.get_secret_value().strip()
    print("配置读取: OK（env=%s, model=%s）" % (s.env, s.model_name))
    print("密钥长度: %d | 后 4 位: ****%s" % (len(key), key[-4:] if key else "----"))

    placeholder = (not key) or len(key) < 20 or bool(PLACEHOLDER.match(key))
    if placeholder:
        print("结论: 当前是占位值 —— W2 阶段允许（测试走 MockTransport，不联网）")
        print("待办: W8 真调模型前，把 .env 的 APP_OPENAI_API_KEY 换成真实值；")
        print("      .env 已被 .gitignore 忽略，永不提交。换完再跑一次本脚本应显示「看起来像真实 key」。")
        return 0

    print("结论: 看起来像真实 key（本脚本不校验其有效性，以一次真实调用为准）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
