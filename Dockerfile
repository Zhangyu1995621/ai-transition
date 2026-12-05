# syntax=docker/dockerfile:1
# 启用 BuildKit 新语法，才能用下面的 bind mount；不产生镜像层是体积优化的关键
# ===== 阶段 1：builder —— 只负责把依赖下载 / 编译成 wheel =====
# slim 基于 glibc，官方 wheel 直接可用；别用 alpine(musl) 自找编译
FROM python:3.11-slim AS builder
# 构建期工作目录，与运行期彻底隔离
WORKDIR /build
# 只先 COPY 依赖清单，不 COPY 源码：改一行代码不会让依赖层缓存失效
COPY requirements.txt requirements-w2.txt requirements-w3.txt ./
# 打成 wheel；--no-cache-dir 不留 pip 缓存；三份依赖一次性装完
RUN pip wheel --no-cache-dir --wheel-dir /wheels \
    -r requirements.txt -r requirements-w2.txt -r requirements-w3.txt

# ===== 阶段 2：runtime —— 只带运行真正需要的东西 =====
# 与 builder 同基础镜像，保证 C 扩展 ABI 一致
FROM python:3.11-slim AS runtime
# 日志实时刷出，否则容器日志会攒着不显示；不写 .pyc，镜像层更干净
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
# 运行期工作目录
WORKDIR /app
# 用 bind mount 临时挂入 builder 的 wheel：只在 RUN 执行期间可见，不写进镜像层
# 对比 COPY --from：那种写法会留下一个约 30MB 的 wheel 层，后续 rm 也消不掉
RUN --mount=type=bind,from=builder,source=/wheels,target=/wheels \
    pip install --no-cache-dir /wheels/*
# 源码放在依赖之后：改一行代码不会让依赖层缓存失效
COPY src/ /app/src/
# 建非 root 用户并授权，减小逃逸风险
RUN useradd -r -u 10001 appuser && chown -R appuser /app
# 切换身份：应用被攻破时拿不到系统完整权限
USER appuser
# 文档性声明，实际端口由 docker run -p 映射
EXPOSE 8000
# exec 数组形式：uvicorn 是 PID 1，能收 SIGTERM 优雅退出
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
