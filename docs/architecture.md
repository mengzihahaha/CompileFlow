# RISC-V 并行编译可视化平台 - 架构文档

## 系统架构

```
用户浏览器 → nginx (80) → frontend (5173) / backend (8000)
                │
                ├── /       → React SPA
                ├── /api    → FastAPI REST
                └── /ws     → WebSocket 编译器实时通信
```

## 后端

- **框架**: FastAPI + Uvicorn
- **WebSocket**: `/ws/compile`，JSON 消息协议
- **模块**: engine / parallel / codegen / riscv / llm / dl

## 前端

- **框架**: React 18 + TypeScript + Vite
- **可视化**: d3.js v7
- **状态管理**: React hooks (useCompiler, useWebSocket)

## 开发

```bash
# 后端
cd backend && uvicorn main:app --reload

# 前端
cd frontend && npm run dev

# Docker
docker compose -f docker-compose.dev.yml up
```
