# 上海最高气温多源聚合预测系统

聚合多家天气 API 的预报数据，通过集合预报算法预测上海当天/次日最高气温，并以 Web 仪表板展示。结算依据为 [Wunderground 浦东机场 (ZSPD) 站](https://www.wunderground.com/history/daily/cn/shanghai/ZSPD) 的观测值。

## 环境要求

| 工具 | 版本 |
|------|------|
| Python | 3.10+ |
| Node.js | 18+ |
| npm | 9+（随 Node 18 自带） |

## 快速开始

### 1. 克隆与进入项目

```bash
git clone <repo-url> && cd weather-for-poly
```

### 2. 后端

```bash
# 创建并激活虚拟环境
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 用编辑器打开 .env，按需填写 API Key（见下方说明）

# 启动开发服务器
uvicorn app.main:app --reload
```

后端默认运行在 **http://127.0.0.1:8000**。启动后会立即执行一次数据采集，后续按 `COLLECT_HOURS`（默认 6、12、18 点）自动定时采集。

### 3. 前端

```bash
cd frontend
npm install
npm run dev
```

前端开发服务器运行在 **http://localhost:5173**，`/api` 请求会自动代理到后端 `http://127.0.0.1:8000`。

打开浏览器访问 http://localhost:5173 即可查看仪表板。

### 4. 生产构建

```bash
cd frontend
npm run build    # 输出到 frontend/dist
```

构建完成后，后端会自动从 `frontend/dist` 提供静态文件，无需单独启动前端——直接访问 http://127.0.0.1:8000 即可。

## 环境变量

复制 `.env.example` 为 `.env` 后填写。Open-Meteo 免费无需 Key，其余为可选：

| 变量 | 用途 | 获取地址 |
|------|------|----------|
| `OWM_API_KEY` | OpenWeatherMap 预报 | https://openweathermap.org/api |
| `WEATHERAPI_KEY` | WeatherAPI 预报 | https://www.weatherapi.com/ |
| `VISUAL_CROSSING_KEY` | Visual Crossing 预报 | https://www.visualcrossing.com/ |

可选高级配置（一般无需修改）：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DB_PATH` | `data/weather.db` | SQLite 数据库路径 |
| `COLLECT_HOURS` | `[6, 12, 18]` | 每日自动采集时刻（UTC+8） |

## 数据源

| 来源 | 模型 | 是否需要 Key |
|------|------|-------------|
| Open-Meteo | GFS、ECMWF、JMA、GEM、ICON | 否 |
| OpenWeatherMap | 1 个模型 | 是 |
| WeatherAPI | 1 个模型 | 是 |
| Visual Crossing | 1 个模型 | 是 |

## 项目结构

```
weather-for-poly/
├── app/                  # FastAPI 后端
│   ├── main.py           # 应用入口 & 定时任务
│   ├── config.py         # 配置（坐标、API Key、DB 路径）
│   ├── database.py       # SQLite 读写
│   ├── aggregator.py     # 集合预报算法
│   ├── models.py         # Pydantic 数据模型
│   ├── collectors/       # 各数据源采集器
│   └── routers/          # API 路由
├── frontend/             # React + Vite + TypeScript 前端
├── tests/                # pytest 测试
├── data/                 # SQLite 数据库目录
├── requirements.txt      # Python 依赖
└── .env.example          # 环境变量模板
```

## 测试

```bash
pytest tests/
```

## 常用 API

| 端点 | 说明 |
|------|------|
| `GET /api/forecast` | 获取聚合预测结果 |
| `GET /api/sources` | 获取各数据源最新预报值 |
