# API 契约（W3 起生效）

> 自动生成：`docs/openapi.json`（由 `app.openapi()` 导出）。`/docs` 与 `/redoc` 只是它的两种渲染。
> 本文件列出**机器可读契约之外**的业务约定：错误码、触发条件、调用方应该做什么。

## 1. 统一错误响应体

所有失败路径（422 / 404 / 429 / 500）都返回同一种结构，调用方只需解析一次：

```json
{
  "code": "DOC_NOT_FOUND",
  "message": "文档不存在",
  "request_id": "rid-from-gateway",
  "data": null
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `code` | str | 业务码，供程序化分支；**不要**用 `message` 做判断 |
| `message` | str | 人类可读文案，可能随版本调整 |
| `request_id` | str | 与 W2 结构化日志同源，报障时直接把这个值给运维 |
| `data` | object / null | 补充信息；422 时为 `{"errors": [{"loc": [...], "msg": "..."}]}` |

## 2. 业务码表

| 业务码 | HTTP | 触发条件 | 调用方建议动作 |
|---|---|---|---|
| `INVALID_PARAM` | 422 | 缺字段 / 类型错 / 越界 / 路径参数非整数 | 按 `data.errors[].loc` 修正入参后重试；不要盲目重试 |
| `DOC_NOT_FOUND` | 404 | 按 ID 查或删不存在的文档 | 视为终态，刷新列表；不要重试 |
| `RATE_LIMITED` | 429 | 触发限流（W5 实现） | 读 `Retry-After` 头后退避重试 |
| `HTTP_ERROR` | 4xx / 5xx | 上表未覆盖的 HTTP 异常 | 记录 `request_id`，按状态码决定是否重试 |
| `INTERNAL_ERROR` | 500 | 任何未预期异常 | 可重试一次；仍失败则带 `request_id` 报障 |

## 3. 状态码语义

| 场景 | 状态码 | 说明 |
|---|---|---|
| `POST /documents` 成功 | 201 | 带 `Location: /documents/{id}` |
| `GET /documents` 成功 | 200 | `limit` 范围 1–100，默认 10 |
| `DELETE /documents/{id}` 成功 | 204 | **无响应体** |
| 参数校验失败 | 422 | 由 pydantic 在进入视图前拦截 |
| 资源不存在 | 404 | 映射成 `DOC_NOT_FOUND` |
| 模型客户端未就绪 | 503 | `/chat` 降级，可稍后重试 |

## 4. 链路 ID

- 请求带 `X-Request-ID` 就透传，否则由中间件生成 `uuid4().hex`。
- 响应头 `X-Request-ID` 与错误体 `request_id`、W2 的 JSON 日志三者同值。
- 排障命令：`python scripts/w2_demo.py 2>&1 | jq 'select(.request_id=="rid-from-gateway")'`。

## 5. 出参过滤

`DocumentOut` 未声明的字段（如仓储内部的 `internal_note`）**不会**出现在响应里。
这是 `response_model` 的职责，不要靠视图函数手动删字段——手动删迟早会漏。

## 6. 接口清单（来自 openapi.json）

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/health` | 健康检查（容器 / 网关探针） |
| POST | `/documents` | 创建文档 |
| GET | `/documents` | 文档列表（`limit`） |
| GET | `/documents/{doc_id}` | 按 ID 查文档 |
| DELETE | `/documents/{doc_id}` | 删除文档 |
| POST | `/chat` | 对话（复用 W2 的 `AsyncLLMClient`） |
