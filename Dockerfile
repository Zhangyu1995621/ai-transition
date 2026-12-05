# ===== 阶段 1：builder —— 只负责把依赖下载 / 编译成 wheel =====
FROM python:3.11-slim AS builder        # slim 基于 glibc，官方 wheel 直接可用；别用 alpine(musl) 自找编译
WORKDIR /build                          # 构建期工作目录，与运行期彻底隔离
COPY requirements.txt requirements-w2.txt requirements-w3.txt ./  # 只先 COPY 依赖清单，不 COPY 源码
RUN pip wheel --no-cache-dir --wheel-dir /wheels \  # 打成 wheel；--no-cache-dir 不留 pip 缓存
    -r requirements.txt -r requirements-w2.txt -r requirements-w3.txt  # 三份依赖一次性装完

# ===== 阶段 2：runtime —— 只带运行真正需要的东西 =====
FROM python:3.11-slim AS runtime        # 与 builder 同基础镜像，保证 C 扩展 ABI 一致
ENV PYTHONUNBUFFERED=1 \               # 日志实时刷出，否则容器日志会攒着不显示
    PYTHONDONTWRITEBYTECODE=1          # 不写 .pyc，镜像层更干净
WORKDIR /app                           # 运行期工作目录
COPY --from=builder /wheels /wheels    # 只拷 wheel，不拷编译器、不拷构建缓存
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels  # 装完立刻删，体积再降一截
COPY src/ /app/src/                    # 源码放在依赖之后：改一行代码不会让依赖层缓存失效
RUN useradd -r -u 10001 appuser && chown -R appuser /app  # 建非 root 用户并授权，减小逃逸风险
USER appuser                           # 切换身份：应用被攻破时拿不到系统完整权限
EXPOSE 8000                            # 文档性声明，实际端口由 docker run -p 映射
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]  # exec 数组形式：uvicorn 是 PID 1，能收 SIGTERM 优雅退出
