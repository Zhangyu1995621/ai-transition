# ai-transition

> **一句话原则**：你要解决的不是「学会大模型」，而是「让用人单位相信你能独立交付一个线上系统」。所有动作都围绕这一句。

`24 周` · `4 阶段` ·  `W1–W8 每个任务点带原理 / 步骤 / 命令 / 验收详解`

<!-- W1 任务 4 完成后，把下面这行取消注释（用户名已填好）：
![CI](https://github.com/Zhangyu1995621/ai-transition/actions/workflows/ci.yml/badge.svg)
-->

**当前状态：阶段一 · W1 已完成，W2 进行中（工程化）**。仓库已具备 W1 骨架、W2 配置校验与结构化日志模块；作品、评测报告按周次逐步生成。下面所有「计划 / 进行中 / 已完成」均如实标注，**没做完的不会写成做完**。

---

## 这是什么，为什么做

一个公开的、可勾选的 24 周转行执行清单，以及随周次生长的作品集索引。

- **背景**：2019 年软件工程本科毕业，此后 7 年在 K12 教育行业做教研与内容结构化——知识点体系、教材版本映射、评分标准与答案等价规则、题库标注与质检。2026 年起系统恢复工程能力，目标是北方城市 toB / 政企方向的 AI 应用开发与交付岗。
- **为什么公开**：作品是学历替代物。面试官没法验证一段空白，但能当场点开 Demo、跑评测脚本、翻打卡记录。这个仓库的作用就是**让过程可查**，而不是事后补一份漂亮简历。
- **策略**：不指望一步到位拿到「大模型开发工程师」这个 title。用「工程交付能力 + 行业理解」做差异化，先通过 AI 实施 / 交付 / 教研交叉岗上车，入职后 6–12 个月用真实上线项目把 title 换回来。
- **北方适配**：北方 AI 岗位以 toB / 政企 / 国企数字化为主，私有化部署、内网知识库、信创适配是硬需求，不少 JD 明写「直接面对业务部门沟通需求，不设中间产品经理转译」。所以 **W16 的 Ollama + Qwen 内网一键部署是必做项，不是加分项**。

企业 2026 年缺的不是会调 API 的人，是能扛 RAG 全链路、评测、幻觉治理、成本与延迟、以及直面业务部门沟通的人。这份清单就是按这句需求倒推出来的。

## 24 周路线图

| 阶段            | 周次      | 时间      | 目标                                 | 阶段产出                                   |
| ------------- | ------- | ------- | ---------------------------------- | -------------------------------------- |
| 一 · 补工程基线     | W1–W8   | 0–2 个月  | 重新能写生产级代码，**不碰** PyTorch / 线代 / 论文 | 公网可访问的 FastAPI 服务 + 第 1 篇博客            |
| 二 · 三个作品与评测体系 | W9–W16  | 3–4 个月  | 作品是学历替代物，评测报告对应 JD 里最难的那句要求        | 作品 1 RAG、作品 2 Agent、作品 3 评测流水线 + 私有化部署 |
| 三 · 简历与面试     | W17–W20 | 第 5 个月  | 把 7 年写成行业侧；用指标和取舍答题，不背概念           | 简历 v1、北方岗位地图、8 题答案卡                    |
| 四 · 投递与第一张船票  | W21–W24 | 第 6 个月起 | 三不挑：不挑 title、不挑薪资、不挑公司规模           | 3–5 场面试 → 第一张船票                        |

### 每周产出索引（完整任务与验收口径见清单 HTML）

**阶段一 · W1–W8**

| 周   | 主题              | 本周产出                          | 验收（怎么算做完）                |
| --- | --------------- | ----------------------------- | ------------------------ |
| W1  | 环境重建与 Python 手感 | 带 CI 徽章的项目骨架仓库                | push 一次，Actions 自动变绿     |
| W2  | Python 工程化      | 多模型 API 统一客户端雏形               | 断网 / 超时场景下不崩，日志能定位问题     |
| W3  | FastAPI 服务化     | 一个 CRUD API，含 `/docs` 与接口测试   | `docker build` 后能跑通全部接口  |
| W4  | 数据库与缓存          | `docker compose up` 一条命令起完整后端 | 换一台机器、清空容器后能一键复现         |
| W5  | 生产化护栏           | 上线检查清单 + 压测结果                 | 能说清 100 并发下 P95 延迟和瓶颈    |
| W6  | 部署到公网           | 公网可访问的 API 地址                 | 手机 4G 能打开 `/docs`        |
| W7  | 综合项目：文档管理后端     | 作品 0：文档服务 v0.1.0              | 陌生人照 README 能在 10 分钟内跑起来 |
| W8  | 复盘与转段           | 博客 1 + 第一次 LLM 调用记录           | 博客发出去，简历近期项目有链接可放        |

**阶段二 · W9–W16**

| 周   | 主题                  | 本周产出                                                       |
| --- | ------------------- | ---------------------------------------------------------- |
| W9  | LLM API 与统一调用层      | `llm-gateway` 模块（换供应商上层零改动）                                |
| W10 | Prompt 与上下文工程       | Prompt 实验记录表 + 10 组 A/B 对比                                 |
| W11 | RAG ① 解析与切片         | 可复用解析切片模块 + 3 种切片对比报告（结合原行业）                               |
| W12 | RAG ② 检索链路          | 检索链路 v1，能报出 Recall@5 从多少提到多少                               |
| W13 | RAG ③ 生成与作品 1 上线    | Demo + 仓库 + 博客 2，答案带引用、能拒答                                 |
| W14 | Agent ① 工具与编排       | 能完成 3 步以上任务的 Agent 原型                                      |
| W15 | Agent ② 稳定性与作品 2 上线 | 失败工具能优雅兜底，执行轨迹可回放                                          |
| W16 | 评测体系与私有化部署          | 作品 3：100 条评测集 + 自动化评测 + 评测报告 + Ollama/Qwen 内网一键起（**北方必做**） |

**阶段三 · W17–W20**：简历 v1 + 作品集主页 → 60–80 家目标公司清单与投递追踪表 → 题库 / 架构图 / 3 分钟自述稿 → 项目讲述脚本 + 8 题答案卡（任抽一题 2 分钟答完并带出具体数字）。

**阶段四 · W21–W24**：第 1 轮投递拿 3–5 场面试 → 按被拒原因迭代出作品 v1.1 与更新后的评测报告 → 第 2 轮投递谈 offer → 入职计划与 24 周产出归档。

---

## 技术栈（按阶段逐步引入，不是一次性全装）

| 领域      | 工具                                                                                                                                              |
| ------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| 工程基线    | Python 3.11+、Git / GitHub、GitHub Actions、pytest + pytest-cov、mypy、pydantic / pydantic-settings、asyncio / httpx / tenacity、结构化日志                 |
| 服务与数据   | FastAPI + TestClient、SQLAlchemy 2.0 + Alembic、PostgreSQL、Redis、Docker / docker compose、Nginx + HTTPS + systemd、Ubuntu 轻量云服务器（北方节点）、locust / wrk |
| LLM 与应用 | DeepSeek / 通义 / OpenAI 兼容 API、Ollama、结构化输出（JSON Schema）、Function Calling、LangGraph / LangChain、Prompt 版本管理                                      |
| RAG 与评测 | pgvector / Milvus / Chroma、BM25 + RRF + Rerank、查询改写、RAGAS、Langfuse（可自建）、RAGFlow / Dify 源码、Gradio / Streamlit                                    |
| 私有化     | Ollama + Qwen 内网部署、docker compose 一键起、数据不出域                                                                                                     |

**只用免费资源**：官方文档优先，课程只作查漏补缺。任何「几万块、包就业、零基础高薪」的话术直接跳过。每个作品必须有：公网 Demo 链接、GitHub 仓库、一篇讲指标的博客。

---

## 目录结构

```
ai-transition/
├── README.md                       # 本文件：定位 / 路线图 / 怎么跑 / 怎么验
├── .gitignore                      # 官方 Python 模板 + 项目专属忽略项
├── LICENSE                         # MIT
├── progress/                       # 每周导出的打卡 Markdown【要提交】
├── eval/                           # 评测集与金标【要提交】
├── reports/                        # 评测报告 / 消融表 / 延迟数据【要提交】
├── docs/                           # W2 起：日志规范等工程文档【要提交】
├── scripts/                        # W2 起：本地演示与检查脚本
├── src/                            # W1 起逐步建立
├── tests/                          # W1 起逐步建立
├── .github/workflows/ci.yml         # W1 任务 4 建立
├── requirements.txt                # W1 起
├── requirements-w2.txt             # W2 起：pydantic / httpx / tenacity 等
└── requirements-dev.txt            # W1 起
```

带「逐步建立」字样的目录在 W1 之前不存在是正常的；清单每周任务会说明何时创建。`.gitignore` 中特意注明**不要忽略** `progress/`、`eval/`、`reports/`、`docs/`、`.github/`——它们是作品证据，必须进版本库。

---

## 快速开始

### 现在就能跑（仓库骨架阶段）

```bash
git clone git@github.com:Zhangyu1995621/ai-transition.git
cd ai-transition
git status                          # 应为干净工作区
git ls-files                        # 不应出现 .env / .venv / 任何密钥文件
```

### W1 之后（工程骨架就绪）

```bash
python -m venv .venv
source .venv/bin/activate                  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
pytest -q --cov=src --cov-report=term-missing
```

### W3 之后（FastAPI 服务）

```bash
uvicorn src.main:app --reload
# 打开 http://127.0.0.1:8000/docs
```

### W4 之后（完整后端）

```bash
docker compose up -d
```

> 上面每块命令标了起始周次。**没到那一周就跑不通是预期行为**，不是文档写错——清单的验收口径要求「陌生人只读 README 照抄命令能成功」，那条验收在对应周次完成后才生效。

---

## 环境变量样例

真实 `.env` **永不提交**（见 `.gitignore`）。仓库里只提交一份无真实值的 `.env.example`，复制后填值即可：

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
# 然后编辑 .env，逐项填入真实值；.env 已被 .gitignore:66 忽略
```

W2 起用 `pydantic-settings` 读取（`src/config.py`），所有键必须带 `APP_` 前缀：

```ini
APP_OPENAI_API_KEY=           # 必填，SecretStr 包装，日志与 repr 均不显示明文
APP_LLM_BASE_URL=
APP_MODEL_NAME=
APP_REQUEST_TIMEOUT=          # 1–120
APP_ENV=                      # dev / test / prod
APP_DEBUG=
APP_LOG_LEVEL=
APP_MAX_CONCURRENCY=          # 1–50
```

优先级为 **构造参数 > 环境变量 > `.env` > 默认值**。缺 `APP_OPENAI_API_KEY` 时 `Settings()` 立即抛 `ValidationError` 并点名字段；类型错、越界、`prod + debug=true` 同样在启动阶段被拒绝，不会静默用默认值。启动时可用 `settings_snapshot()` 打印脱敏配置（密钥只留后 4 位）。

> **W8 待办**：`.env` 里的 `APP_OPENAI_API_KEY` 目前是占位值。真调模型前换成真实 key，再跑
> `.venv/Scripts/python.exe scripts/check_env.py` 自查（脚本不打印密钥明文）。W2 阶段用
> `httpx.MockTransport`，不联网、不需要真实 key，所以现在显示「占位值」属正常。

---

## W2 日志与排障

完整字段表、脱敏规则和级别约定见 [docs/logging.md](docs/logging.md)。项目日志由 `src/logging_conf.py` 输出为**单行 JSON**并写到 stdout：

| 字段 | 含义 |
| --- | --- |
| `ts` / `level` / `msg` / `logger` | 秒级时间、级别、点分事件名、模块名 |
| `request_id` | 一次调用的链路 ID，由 `ContextVar` 自动注入；并发 Task 之间不串线 |
| `model` / `latency_ms` / `tokens` / `status` / `err_type` | 业务埋点，来自 `extra={}` |
| `exc` | 仅 `exc_info=True` 的 ERROR 日志附带堆栈 |

硬规则：**不打印 API Key 明文**（`SecretStr` 只在快照里留后 4 位）、**不打印用户正文全文**（只记 `prompt_len`）、ERROR 必须带堆栈。`src/clients/base.py` 会输出 `llm.call.start` / `llm.call.ok` / `llm.call.fail` 三类事件。

快速验证（在 `D:\ai-transition` 根目录，已激活 `.venv` 时用 `python`；未激活则换成 `.venv/Scripts/python.exe`）：

```bash
python scripts/w2_demo.py
python -m pytest tests/test_w2.py -q -k "json_log or contextvar"
```

`w2_demo.py` 用 `httpx.MockTransport` 模拟供应商，不联网、不花 token，会依次演练正常调用、20 条并发、401 / 429 / 超时三种故障。装了 `jq` 时可按链路或级别过滤：

```bash
python scripts/w2_demo.py 2>&1 | jq -c 'select(.request_id=="rid-1")'
python scripts/w2_demo.py 2>&1 | jq -c 'select(.level=="ERROR") | {ts,msg,err_type,latency_ms}'
```

没装 `jq` 也没关系，直接看 stdout 里以 `{"ts":` 开头的行即可；项目日志本身就是 JSON，不需要额外解析才能读。若某次调用失败，先用 `request_id` 把 start / fail 两条日志捞齐，再看 `exc` 堆栈和 `err_type` 定位是密钥、限流还是超时。

---

## 环境校验（W1 任务 1）

照抄下面四条，把本机实际输出填进第三列。任何一条不满足就先修环境，不要往下走。

| 命令                                              | 期望                   | 本机结果 |
| ----------------------------------------------- | -------------------- | ---- |
| `python --version`                              | 3.11+                | _待填_ |
| `docker run hello-world`                        | `Hello from Docker!` | _待填_ |
| `ssh -T git@github.com`                         | 返回你的 GitHub 用户名      | _待填_ |
| `python -c "import sys; print(sys.executable)"` | 路径落在 `.venv` 目录内     | _待填_ |

补一条安全检查，应**无任何输出**：

```bash
git ls-files | grep -E '\.env|\.venv|id_ed25519|id_rsa|\.pem' || echo "PASS: 无敏感文件被跟踪"
```

---

## 怎么算做完（验收口径）

**仓库级（W1 任务 2）**

- `git status` 干净；`git ls-files` 里没有 `.env` / `.venv` / 密钥文件。
- 在另一个临时目录 `clone` 一遍，**只读 README** 操作，每条命令都能照抄执行成功；记录卡住的每一步并回改文档（清单里叫「陌生人演练」，这一步会暴露大量想当然的省略）。
- GitHub 仓库页面能看到 **LICENSE 徽标**（说明许可证被正确识别）。
- 首次提交用约定式提交：`chore: init repo skeleton`。

**每周级**

清单里每条 `验收` 都是可验证动作，不是「学完某章」——例如「手机 4G 能打开 `/docs`」「能报出 Recall@5 从多少提到多少」「故意给一个会失败的工具，系统能优雅兜底而不是崩掉」。没过验收就不往下推进。

---

## 诚信与合规

- **不编造技术经历**，不写「精通」「生产级」「X 年 AI 经验」；转型动机如实说，技术面一问就穿。
- **所有数字只从日志和评测报告来**：Recall@5、引用可溯率、拒答准确率、P95 延迟都要能指向 `reports/` 里的文件与复现命令。公开基准数据只用于判断实验有没有跑歪，不抄进简历。
- **K12 场景合规**：作品一律面向教师 / 学校 / 管理者，不做面向学生的自动解题与代写；语料只用公开文件或自造示例，不收录学生姓名、成绩等未成年人数据；校内场景强调数据不出域、引用可溯。
- **状态如实标注**：计划 / 进行中 / 已完成三态不混用。

---

## 作品集索引

| 作品                      | 周次      | 状态      | Demo | 仓库 / 报告 | 博客   |
| ----------------------- | ------- | ------- | ---- | ------- | ---- |
| 作品 0 · 文档服务 v0.1.0      | W7      | 计划      | _待填_ | _待填_    | —    |
| 作品 1 · RAG 问答（带引用 / 拒答） | W13     | 计划      | _待填_ | _待填_    | _待填_ |
| 作品 2 · 工具调用 Agent       | W15     | 计划      | _待填_ | _待填_    | _待填_ |
| 作品 3 · 评测流水线 + 私有化部署    | W16     | 计划      | _待填_ | _待填_    | _待填_ |
| 校内课标与教务制度问答助手（K12 定向）   | W13–W16 | 实施方案已就绪 | _待填_ | _待填_    | _待填_ |

> 链接占位按要求留在末尾，部署后逐个替换：
> **Demo**：`<待 W6 部署后填写>` ｜ **作品集主页**：`<待 W17 后填写>` ｜ **博客**：`<待 W8 后填写>` ｜ **评测报告**：`<待 W16 后填写>`

---

## 边界与止损

这是一份**带退出条件**的计划，写下来是为了到时候照做，而不是靠情绪硬扛：

- 薪资预期下调 20–40%，第一份是买赛道入场券，不是跳槽涨薪。
- 不挑 title、不挑薪资、不挑公司规模；只问一句：能不能碰真实上线项目。
- 6 个月、200+ 投递、作品齐备仍无面试 → 切到 AI 实施 / 售前 / 评测 / 产品岗继续投，不死磕开发 title。
- 入职后 6–12 个月：主导 1 个上线项目，再内部转岗或跳到「大模型开发工程师」。

---

## Roadmap

- [ ] 阶段一 W1–W8 · 工程基线（**当前**）
- [ ] 阶段二 W9–W16 · 三个作品与评测体系
- [ ] 阶段三 W17–W20 · 简历与面试
- [ ] 阶段四 W21–W24 · 投递与第一张船票

进度以 `progress/` 下每周导出的 Markdown 为准，不以本文件的勾选为准。

---

## 复用了这份清单？

Fork 之后建议改这四处：城市三档换成你自己的目标城市、W11 的「结合原行业」换成你真实做过的行业文档、投递岗位关键词换成你的目标岗、每周可投入时长决定要不要把 24 周拉长。清单是执行工具，不是标准答案。

本仓库是个人学习记录，欢迎提 issue 交流；不接受「包就业」「保offer」类推广。

## License

[MIT](LICENSE) · Copyright (c) 2026 `Zhangyu1995621`

可自由使用、复制、修改、分发，包括商用，**只需保留版权声明与许可声明**。代码与文档同样适用。
