# frontend — React + Vite 仪表板

```bash
npm install
npm run dev      # 开发（代理 /api → localhost:8000）
npm run build    # 构建静态文件到 dist/
```

- `src/App.tsx` — 主布局
- `src/components/` — ForecastCard / SourceComparison / HistoryChart / AccuracyRanking
- `src/hooks/useWeatherData.ts` — 数据请求 hook
- `src/api/client.ts` — 后端 API 封装
- `src/types/index.ts` — TypeScript 类型
