# W3 部署与镜像体积对照（本机实测 · 2026-12-05）

这份文档记录 `docker build` 的真实过程、两个镜像的体积差，以及三个「照着示意抄会踩」的坑。
所有数字都来自本机 Docker Desktop 29.9.3（Server 29.9.3 / linux），不是估算。

## 1. 镜像体积对照

| 镜像 | Tag | 体积 | 结构 |
| --- | --- | --- | --- |
| 多阶段（优化后） | `ai-transition-api:v0.1` | **267MB** | builder 打 wheel → runtime 用 bind mount 安装 → 非 root |
| 单阶段 | `ai-transition-api:single` | 284MB | 一层装完，默认 root |
| 差值 | — | **17MB（约 6%）** | 多阶段更小 |

补充一次中间结果：最初的多阶段版本写的是 `COPY --from=builder /wheels /wheels` + `RUN pip install ... && rm -rf /wheels`，
实测 **291MB，反而比单阶段大 7MB**。原因是 Docker 层不可缩减：`COPY` 单独产生一个约 30MB 的 wheel 层，
后续 `rm` 只是在上层写删除标记，那一层仍留在镜像里。改成 BuildKit bind mount 后才降到 267MB。

> 结论：多阶段本身不保证更小。真正省体积的是「别把构建产物写进镜像层」。
> 本项目依赖全是预编译 wheel、没有需要 gcc 编译的 C 扩展，所以差值只有 17MB；
> 换成需要编译的依赖时，差距会大得多。

## 2. 构建与运行

```bash
cd /d/ai-transition

# 多阶段（推荐）
docker build -t ai-transition-api:v0.1 -f Dockerfile .

# 单阶段对照
docker build -t ai-transition-api:single -f Dockerfile.single .

# 按清单原样启动；本机 8000 被占用时把左侧端口换成 18080
docker run --rm -p 8000:8000 --env-file .env.example ai-transition-api:v0.1
docker run --rm -p 18080:8000 --env-file .env.example ai-transition-api:v0.1
```

`--env-file .env.example` 加载的是**空值模板**，不是真实配置。服务仍能启动：
`lifespan` 里 `AsyncLLMClient()` 会抛 `ValidationError`，被捕获后只记一条
`{"msg":"llm.disabled","err_type":"ValidationError"}` 警告，其余 CRUD 接口正常工作，
`/chat` 返回 503「模型客户端未就绪」。这是预期的优雅降级，不是构建失败。

## 3. 容器内验证

`tests/test_api.py` 用 `TestClient` 在进程内跑；`scripts/smoke_container.py` 把同一套断言
搬到真实 HTTP 链路上（socket → uvicorn → ASGI），能抓到「本机全绿、容器里端口不通」这类问题。

```bash
# 另开终端
API_BASE_URL=http://127.0.0.1:8000 python scripts/smoke_container.py
# 本机映射为 18080 时
API_BASE_URL=http://127.0.0.1:18080 .venv/Scripts/python.exe scripts/smoke_container.py
```

本机实测：**18/18 passed**，退出码 0。覆盖：

- `/health` 200、`/docs` / `/redoc` / `/openapi.json` 200、OpenAPI 4 条路径与 `ErrorResponse` schema
- `POST /documents` → 201 + `Location`，内部字段 `internal_note` 未泄露，响应带 `X-Request-ID`
- 列表 / 详情 / 删除 200 / 200 / 204；不存在的 ID → 404 + `DOC_NOT_FOUND`
- `limit=0` 与路径参数非数字 → 422 + `INVALID_PARAM`；路由不存在 → 404 统一结构
- 空配置下 `/chat` → 503 优雅降级

容器内安全核对：

```text
docker exec w3api id
→ uid=10001(appuser) gid=999(appuser) groups=999(appuser)

docker exec w3api sh -c "which gcc || echo 'gcc: absent'; ls -a /app | grep -E '^\.env$|\.git' || echo '.env/.git: absent'"
→ gcc: absent
→ .env/.git: absent
```

## 4. 三个真实踩过的坑

**① Dockerfile 不支持行尾注释。** 下面这样写会在 build 阶段直接报错：

```dockerfile
ENV PYTHONUNBUFFERED=1 \   # 日志实时刷出
    PYTHONDONTWRITEBYTECODE=1
# ERROR: failed to solve: Syntax error - can't find = in "\ "
```

Docker 只认行首 `#`。行尾注释会被拼进指令参数，`ENV` 解析失败。
把注释移到指令上方的独立行，教学密度不变、语法合法。`COPY`、`CMD` 同理。

**② `.dockerignore` 的行尾注释会让规则静默失效。** `*.md   # 说明文档` 这整行被当成一个文件模式，
`*.md` 实际没有生效。本项目的 Dockerfile 只 `COPY src/`，暂时没受影响；改成 `COPY . .` 就会把文档带进上下文。

**③ `COPY --from=builder /wheels /wheels` 不是零成本。** 见第 1 节的 291MB 实测。
正确写法需要第一行 `# syntax=docker/dockerfile:1`，再用：

```dockerfile
RUN --mount=type=bind,from=builder,source=/wheels,target=/wheels \
    pip install --no-cache-dir /wheels/*
```

bind mount 只在 `RUN` 执行期间可见，不产生镜像层；`rm -rf /wheels` 也就不需要了。

## 5. 为什么这样分层

| 写法 | 解决的问题 |
| --- | --- |
| 先 `COPY requirements*.txt` 再 `RUN pip wheel` | 改一行源码不会让依赖层缓存失效，重建从秒级开始 |
| builder / runtime 分离 | 编译器、pip 缓存、wheel 都不进最终镜像 |
| bind mount 挂 wheel | 连 wheel 层也不留下，这是 291MB → 267MB 的关键 |
| `useradd -r -u 10001` + `USER appuser` | 应用被攻破时拿不到 root；镜像里没有 `.env` 可偷 |
| `CMD ["uvicorn", ...]` 数组形式 | uvicorn 是 PID 1，能收到 SIGTERM 优雅退出；shell 形式会多一层 `/bin/sh` |
| `PYTHONUNBUFFERED=1` | 容器日志实时刷出，否则 `docker logs` 会攒着不显示 |

## 6. 与 W4 的衔接

W4 要上 docker-compose（API + PostgreSQL + Redis）。`Dockerfile` 直接作为 compose 里的 `build:` 入口；
届时把 `--env-file .env.example` 换成 compose 的 `env_file:`，并把 `/health` 作为 `healthcheck` 探针。
`docs/deployment.md` 这份体积对照也会补上 compose 镜像与卷的体积数据。
