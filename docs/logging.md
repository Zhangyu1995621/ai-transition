# 日志规范（W2 起生效）

## 输出格式

单行 JSON，写 stdout，一行一个事件；`ensure_ascii=False` 保证中文可读。

| 字段 | 来源 | 说明 |
|---|---|---|
| `ts` | Formatter | 秒级时间戳 |
| `level` | LogRecord | DEBUG / INFO / WARNING / ERROR |
| `msg` | LogRecord | 事件名，用点分命名如 `llm.call.ok`，不要写自然语言长句 |
| `logger` | LogRecord | 模块名，用于过滤 |
| `request_id` | ContextVar + Filter | 一次请求的链路 ID，业务代码不手写 |
| `model` / `latency_ms` / `tokens` / `status` / `err_type` | `extra={}` | 业务埋点字段 |
| `exc` | Formatter | 仅 `exc_info=True` 时附加堆栈 |

## 硬规则（W3 / W5 / W16 不再返工）

1. **绝不打印 API Key 明文**：配置用 `SecretStr`，快照只留后 4 位。
2. **绝不打印用户正文全文**：只记 `prompt_len` / 截断后摘要。
3. **错误必须带 `exc_info=True`**：否则堆栈丢失，线上只能看到一句 `err_type`。
4. **`request_id` 由入口生成/透传**：`X-Request-ID` 有则沿用，无则 `uuid4().hex`；用 `bind_request_id()` 的 context manager 自动 set/reset。

## 级别约定

- `DEBUG`：开发期变量快照（prod 不输出）
- `INFO`：一次外部调用的 start / ok，含耗时与 token
- `WARNING`：可降级但需关注（重试、缓存未命中）
- `ERROR`：调用失败且已抛异常，必须带堆栈

## 排障示例

```bash
python scripts/w2_demo.py 2>&1 | jq 'select(.request_id=="rid-1")'
python scripts/w2_demo.py 2>&1 | jq 'select(.level=="ERROR") | {ts,msg,err_type,latency_ms}'
```