# tests — 后端测试

运行：`pytest tests/`

- `conftest.py` — 内存 SQLite fixture
- `test_database.py` — 建表、CRUD、去重
- `test_collectors.py` — mock API 响应验证解析
- `test_aggregator.py` — 中位数聚合逻辑
- `test_api.py` — FastAPI 端点状态码与格式
