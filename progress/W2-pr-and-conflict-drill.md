# W2 工程化 · PR 与冲突演练记录

> 记录时间：2026-12-04
> 仓库：`Zhangyu1995621/ai-transition`
> 状态口径：**已完成的写已完成，待在 GitHub 网页操作的明确标注「待办」**，不粉饰。

## 1. 为什么要开 PR，而不是直接 push 到 main

- W2 是 `src/` 里第一次出现真正的业务模块（异步客户端、结构化日志），一次改动 6 个文件、411 行新增。
- 直接推 main 没有第二双眼睛，也没有 CI 门禁；PR 把「改动 → 自动验证 → 合并」变成一条可审阅的历史。
- 清单 W2 任务点 4 要求：分支 + PR + CI 门禁 + squash，并在 main 上留一条干净的合并记录。这条记录本身就是面试时可展示的协作证据。

## 2. 本次交付（已完成）

| 项 | 内容 |
|---|---|
| 分支 | `feat/w2-engineering`（基于 `main` @ `a6741c1`） |
| 提交 | `0c6e898 feat(w2): async LLM client, structured logging and 12 acceptance tests` |
| 文件 | `src/clients/base.py`、`src/logging_conf.py`、`tests/test_w2.py`（12 用例）、`docs/logging.md`、`scripts/w2_demo.py`、`README.md` |
| 未入库 | `.env`（`.gitignore` 第 66 行生效）；推送前用 `git diff --cached --name-only` 确认过不在暂存区 |

本机实测（推送前）：

```text
pytest -q --cov=src --cov-report=term-missing   22 passed，src/ 162 语句 0 遗漏，覆盖率 100%
mypy src/ --no-incremental                      Success: no issues found in 10 source files
python scripts/w2_demo.py                       exit 0（401 请求 1 次；429 / timeout 各 3 次；20 条并发）
git diff --cached --check                        0 空白错误
```

CI 门禁（`.github/workflows/ci.yml`）：`on: [push, pull_request]`，同时安装 `requirements.txt` 与 `requirements-w2.txt`，执行 `pytest -q --cov=src`。推分支时已触发一次 run；开 PR 后会再跑一次。

## 3. Git 冲突演练（已完成）

为避免污染待合并的 `feat/w2-engineering` 与 `main`，演练用两个临时分支模拟「两边改同一行」，未推送、未合并进任何长期分支。

```bash
git checkout -b chore/drill-a feat/w2-engineering   # A 侧：模拟 main
# 改 README 第 11 行「当前状态」-> 【A 侧：模拟 main 的改动】
git commit -m "chore(drill): edit status line on side A"

git checkout -b chore/drill-b feat/w2-engineering   # B 侧：基于同一基点，不含 A 改动
# 改同一行 -> 【B 侧：模拟特性分支的改动】
git commit -m "chore(drill): edit same status line on side B"

git merge chore/drill-a    # CONFLICT (content): Merge conflict in README.md
```

冲突现场（README 第 11 行）：

```text
  <<<<<<< HEAD
  **当前状态：…【B 侧：模拟特性分支的改动】**…
  =======
  **当前状态：…【A 侧：模拟 main 的改动】**…
  >>>>>>> chore/drill-a
```

（示例里三行标记前加了两格缩进，否则 `git diff --cached --check` 会把文档中的示例误判为真实冲突残留；真实冲突里它们顶格。）

读法：`HEAD` 是当前分支（B），`=======` 下方是合进来的分支（A）。解决方式是保留两边意图、合并成一行，然后：

```bash
grep -nE '^(<<<<<<<|=======|>>>>>>>)' README.md   # 确认 0 残留
git add README.md
git commit -m "chore(drill): resolve README conflict by merging both sides"
git checkout feat/w2-engineering
git branch -D chore/drill-a chore/drill-b
```

演练产生 3 个提交（`66a7c67` / `6e3f85e` / `2a599fb`，含一个 merge commit），临时分支已全部删除，`git branch -a` 无残留，工作区干净。`feat/w2-engineering` 的 README 仍是 W2 正式版本，未受演练影响。

## 4. PR 四段式描述（待在网页提交）

- **背景**：W2 目标是把 W1 骨架升级成可交付的工程模块——配置校验、异步调用韧性、可检索日志，并用分支 + CI 门禁走一遍协作流程。
- **改了什么**：见第 2 节文件表。核心是 `AsyncLLMClient`（httpx 连接复用 + tenacity 指数退避/jitter 重试 + Semaphore 限流 + 401 短路）与 `logging_conf`（单行 JSON + ContextVar request_id）。
- **怎么验证**：本机 22 passed / `src/` 覆盖率 100% / mypy 零报错 / 离线演示 exit 0；CI 会重跑 `pytest -q --cov=src`。
- **风险与回滚**：全部调用走 `httpx.MockTransport`，不联网、不消耗 token；`.env` 仍是占位值（W8 前才换真实 key）。回滚只需 revert 这条 squash 提交，无数据库 / 线上状态依赖。

## 5. 待办与收尾（尚未完成）

1. 【待办】在 GitHub 网页从 `feat/w2-engineering` 开 PR，粘贴第 4 节描述。
   直达链接：`https://github.com/Zhangyu1995621/ai-transition/pull/new/feat/w2-engineering`
2. 【待办】等 CI 全绿（Actions 页：`https://github.com/Zhangyu1995621/ai-transition/actions`），Squash and merge，删除远端分支。
3. 【待办】本地收尾：

```bash
cd /d/ai-transition
git checkout main
git pull
git branch -d feat/w2-engineering
git fetch --prune
git status -sb          # 应无 ahead/behind
git log --oneline -3    # main 上应有一条 squash 合并记录
```

4. 【待办】W8 真调模型前把 `.env` 的 `APP_OPENAI_API_KEY` 换成真实值，再跑 `scripts/check_env.py`。这**不是 W2 的阻塞项**。
