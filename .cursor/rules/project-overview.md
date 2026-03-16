---
alwaysApply: true
---

# 项目概览

## 项目做什么

- 聚合多家专业天气 API 的预报数据，通过集合预报算法预测上海（及未来更多城市）的当天/次日最高气温，并以 Web 仪表板展示预测结果、多源对比和历史准确率

## 技术栈与关键约定

- 前端：React + TypeScript + Vite + Tailwind CSS + Recharts
- 后端：Python 3.11+ / FastAPI；数据库：SQLite（aiosqlite）
- 包管理：前端 npm；后端 pip + requirements.txt
- 代码规范/工具：后端 ruff；前端 eslint + prettier

## 目录速览

- app/\*\*：后端 FastAPI 应用（入口 main.py）
- app/collectors/\*\*：天气数据采集器（Open-Meteo、OpenWeatherMap、WeatherAPI、Visual Crossing）
- app/routers/\*\*：API 路由定义
- frontend/\*\*：React + Vite 前端应用
- frontend/src/components/\*\*：仪表板可视化组件
- tests/\*\*：后端 pytest 测试
- data/\*\*：SQLite 数据库文件

## 本地开发与调试

- 安装：`pip install -r requirements.txt` + `cd frontend && npm install`
- 启动后端：`uvicorn app.main:app --reload`
- 启动前端：`cd frontend && npm run dev`（Vite dev server 代理 API 到后端）
- 测试：`pytest tests/`
- 构建前端：`cd frontend && npm run build`（产物在 frontend/dist，由 FastAPI 托管）

## 改动要求

- 修改前：确认影响范围（涉及哪些模块/接口/页面）
- 修改后：至少完成 lint、test、关键页面回归 中的 2 项
- 输出代码时：优先给出"最小 diff + 验证步骤"，避免大段背景说明
