"""W3 接口测试的公共夹具：一个干净的仓储 + 用完即清的依赖覆盖。

conftest.py 会被 pytest 自动加载，所以这里只放「所有接口用例都需要的」东西，
不放业务逻辑，避免 W1 / W2 的单元测试被意外影响。
"""
import pytest                                        # pytest 的 fixture 装饰器
from fastapi.testclient import TestClient             # 进程内调用 ASGI app，不监听端口

from src.api.deps import reset_repo                   # 每个用例前把内存仓储清空
from src.api.main import app                          # 待测的 FastAPI 应用对象


@pytest.fixture
def client():
    """用 with TestClient(app) 作为上下文管理器，才会触发 lifespan（startup / shutdown）。"""
    reset_repo()                                      # 清空数据：用例之间互不污染
    with TestClient(app) as c:                        # 进入时启动、退出时关闭连接池
        yield c                                       # 把客户端交给用例
    app.dependency_overrides.clear()                  # 清掉所有假实现，否则会串到下一个用例
