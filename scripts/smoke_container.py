"""容器冒烟测试：把 tests/test_api.py 的断言集合对着真实 HTTP 地址跑一遍。

和 TestClient 的区别：这里走真实 socket → uvicorn → ASGI 整条链路，
能抓到「进程内测试全绿、容器里却起不来 / 端口不通 / 环境变量没生效」这类问题。

用法：
    # 先按清单启动容器
    docker run --rm -p 8000:8000 --env-file .env.example ai-transition-api:v0.1
    # 另开终端（本机映射端口若不是 8000，用 API_BASE_URL 覆盖）
    API_BASE_URL=http://127.0.0.1:8000 python scripts/smoke_container.py

退出码：全部通过为 0，任一失败为 1，可直接接 CI。
"""
from __future__ import annotations

import os                                            # 读取 API_BASE_URL 环境变量
import sys                                           # 用 sys.exit 返回退出码

import httpx                                         # 真实 HTTP 客户端；不依赖 TestClient

BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")  # 容器映射地址，去掉末尾斜杠
results: list[tuple[str, bool, str]] = []            # (用例名, 是否通过, 现场证据)


def check(name: str, cond: bool, detail: str = "") -> None:
    """记录一条断言；不立即中断，跑完整轮再汇总，便于一次看全所有问题。"""
    results.append((name, cond, detail))             # 存入全局结果表
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))  # 实时输出


def main() -> int:
    """按「健康检查 → 文档 → CRUD → 错误码 → 降级」顺序验证，返回进程退出码。"""
    with httpx.Client(base_url=BASE, timeout=5.0) as c:  # 连接复用；5 秒超时避免网络异常挂死

        # --- 1. 健康检查与自动文档 ---
        r = c.get("/health")                          # 探针接口：永远不查依赖
        check("health_200", r.status_code == 200 and r.json() == {"status": "ok"},
              f"status={r.status_code} body={r.text[:80]}")  # 同时校验状态码与响应体
        for p in ("/docs", "/redoc", "/openapi.json"):  # 三份自动文档都必须可访问
            r = c.get(p)                              # 逐个请求
            check(f"doc_{p.strip('/').replace('.', '_')}", r.status_code == 200,
                  f"status={r.status_code}")          # 200 即视为文档生成成功
        spec = c.get("/openapi.json").json()          # 取回契约做结构断言
        check("openapi_paths", set(spec["paths"]) == {"/health", "/documents", "/documents/{doc_id}", "/chat"},
              str(sorted(spec["paths"])))             # 路径集合必须与手册一致，多一条少一条都报错
        check("openapi_error_schema", "ErrorResponse" in spec.get("components", {}).get("schemas", {}),
              "")                                     # 统一错误体必须进 schema，前端才能生成类型

        # --- 2. 创建：201 + Location + 出参过滤 + request_id ---
        r = c.post("/documents", json={"title": "container-smoke", "filename": "s.pdf"})  # 合法入参
        check("create_201", r.status_code == 201,
              f"status={r.status_code} body={r.text[:120]}")  # 创建成功用 201 而非 200
        row = r.json()                                # 解析响应体
        check("create_location", r.headers.get("location", "").startswith("/documents/"),
              r.headers.get("location", ""))          # REST 惯例：201 带 Location 指向新资源
        check("create_no_internal_field", "internal_note" not in row,
              str(sorted(row)))                       # 出参模型必须过滤内部字段，防泄露
        check("create_request_id", bool(r.headers.get("x-request-id")),
              r.headers.get("x-request-id", ""))      # 中间件回写的链路 ID 必须存在
        doc_id = row.get("id")                        # 记下新建 ID，供后续详情 / 删除用

        # --- 3. 列表 / 详情 / 404 / 删除 ---
        r = c.get("/documents", params={"limit": 10})  # 合法分页参数
        check("list_200", r.status_code == 200 and isinstance(r.json(), list),
              f"status={r.status_code}")              # 列表接口返回数组
        r = c.get(f"/documents/{doc_id}")             # 按刚创建的 ID 查
        check("get_200", r.status_code == 200 and r.json().get("title") == "container-smoke",
              f"status={r.status_code}")              # 确认容器里的内存仓储确实保存了数据
        r = c.get("/documents/999999")                # 不存在的 ID
        body = r.json()                               # 解析统一错误体
        check("get_404_unified", r.status_code == 404 and body.get("code") == "DOC_NOT_FOUND"
              and bool(body.get("request_id")),
              f"status={r.status_code} body={r.text[:120]}")  # 404 也要业务码 + 链路 ID
        r = c.delete(f"/documents/{doc_id}")          # 删除刚创建的文档
        check("delete_204", r.status_code == 204 and r.content == b"",
              f"status={r.status_code}")              # 204 语义：成功且无响应体

        # --- 4. 参数校验失败：统一 422 结构 ---
        r = c.get("/documents", params={"limit": 0})  # 越界参数，进入函数体前就会被拦
        body = r.json()                               # 解析统一错误体
        check("limit_422_unified", r.status_code == 422 and body.get("code") == "INVALID_PARAM"
              and bool(body.get("request_id")),
              f"status={r.status_code} body={r.text[:120]}")  # 不能是默认的 {"detail": [...]}
        r = c.get("/documents/abc")                   # 路径参数声明为 int，字符串应被拒
        check("path_type_422", r.status_code == 422 and r.json().get("code") == "INVALID_PARAM",
              f"status={r.status_code}")              # 确认路径参数也走统一 handler

        # --- 5. 路由不存在：也要统一结构 ---
        r = c.get("/no-such-route")                   # 框架级 404，不是视图抛的
        check("unknown_route_404_unified", r.status_code == 404
              and r.json().get("code") == "DOC_NOT_FOUND",
              f"status={r.status_code} body={r.text[:120]}")  # 证明 StarletteHTTPException handler 生效

        # --- 6. 无密钥降级：.env.example 是空模板 ---
        r = c.post("/chat", json={"question": "ping"})  # 合法请求体
        check("chat_degrades_503", r.status_code == 503,
              f"status={r.status_code} body={r.text[:120]}")  # lifespan 捕获配置异常后 /chat 优雅降级

    failed = [name for name, ok, _ in results if not ok]  # 收集所有失败用例名
    print(f"\nSUMMARY: {len(results) - len(failed)}/{len(results)} passed")  # 汇总输出
    if failed:                                        # 有失败
        print("FAILED:", ", ".join(failed))           # 一次列全
        return 1                                      # 非零退出码便于 CI 判红
    return 0                                          # 全绿


if __name__ == "__main__":                            # 作为脚本运行时
    sys.exit(main())                                  # 把汇总结果作为进程退出码
