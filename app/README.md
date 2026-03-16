# app — 后端 FastAPI 应用

- `main.py` — FastAPI 入口 + APScheduler 定时采集
- `config.py` — 配置（API keys、城市坐标）
- `database.py` — SQLite 建表与 CRUD
- `models.py` — Pydantic 数据模型 & API 响应 schema
- `aggregator.py` — 聚合算法（中位数/加权平均）
- `collectors/` — 天气数据采集器
- `routers/` — API 路由
