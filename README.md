# YiQi

YiQi 是一个面向长期交互场景的 AI Agent 项目，围绕**对话、记忆、任务编排与多模型协作**构建完整运行链路。

它不是一个单纯的 prompt 封装，而是一个包含后端网关、前端界面、短期/长期记忆、模型接入与基础设施编排的完整工程化 Agent Runtime。

## 适合做什么

YiQi 当前更适合用于以下场景的原型验证与本地实验：

- 持续多轮对话 Agent
- 带长期记忆的个人助理 / 数字分身
- 基于 Neo4j + Qdrant 的混合记忆检索实验
- 多模型分工协作（chat / reasoning / embedding / reranker）
- 需要 WebSocket 流式输出的 Agent UI

## 当前提供的能力

- FastAPI / WebSocket 后端网关
- Lit + Vite 前端界面
- 基于短期上下文 + 长期记忆的对话流程
- Neo4j 图记忆存储
- Qdrant 向量检索存储
- 可配置的 chat / reasoning / embedding / reranker 模型接入
- Docker Compose 一体化本地启动链路

## 核心运行链路

从当前实现看，一次对话大致经历以下阶段：

1. 接收用户输入
2. 准备近期上下文
3. 提取事实并触发后台记忆整理
4. 检索相关长期记忆
5. 组装最终上下文
6. 调用聊天模型流式生成回复
7. 将结果回写到上下文与事件流

相关实现可参考：
- `core/agent/yiqi.py`
- `core/interface/web/router.py`
- `core/interface/gateway.py`

## 技术栈

- Backend: FastAPI, WebSocket, Pydantic
- Frontend: Lit, Vite
- Storage: Neo4j, Qdrant
- Model SDK: OpenAI-compatible HTTP APIs
- Runtime: Docker Compose

Python 依赖见 `requirements.txt`，前端工程位于 `web/`。

## 项目结构

- `core/`：后端核心逻辑、模型接入、记忆系统、接口层与 schema
- `web/`：前端工程
- `workspace/`：本地运行时配置与工作区数据
- `docker-compose.yml`：本地一体化启动入口
- `AGENTS.md`：AI 编码代理协作约束文档

## 快速开始

### 前置要求

你需要本地具备：

- Docker
- Docker Compose

### 1. 准备环境变量

复制模板：

```bash
cp .env.example .env
```

然后编辑 `.env`，设置你自己的 Neo4j 密码：

```env
YIQI_NEO4J_PASSWORD=your_strong_password
```

> `.env` 仅用于本地开发，不应提交到仓库。

### 2. 首次初始化项目配置

首次运行时，如果 `/app/workspace/yiqi.json` 不存在，容器会进入交互式向导，引导你填写模型、运行时和用户信息。

```bash
mkdir -p workspace
docker compose run --rm yiqi
```

初始化完成后，配置会写入项目根目录下的 `workspace/`。

### 3. 启动完整服务栈

```bash
docker compose up -d --build
```

启动后可访问：

- Web UI: `http://127.0.0.1:17170`
- Health Check: `http://127.0.0.1:17170/health`
- WebSocket Chat: `ws://127.0.0.1:17170/ws/chat`
- Control API: `POST /control/command`
- Neo4j Browser: `http://127.0.0.1:7474`
- Qdrant HTTP: `http://127.0.0.1:6333`

停止服务：

```bash
docker compose down
```

## 配置说明

### 环境变量

基础设施连接优先通过环境变量注入，当前至少包括：

- `YIQI_NEO4J_PASSWORD`
- `YIQI_NEO4J_URI`
- `YIQI_NEO4J_USER`
- `YIQI_QDRANT_HOST`
- `YIQI_QDRANT_PORT`

相关加载逻辑见 `core/configs/config_loader.py`。

### 工作区配置

初始化向导生成的主配置文件位于：

- `workspace/yiqi.json`（本地真实配置，勿提交）

仓库提供示例模板：

- `workspace/yiqi.example.json`

其中包含以下配置域：

- `infra`: Neo4j / Qdrant 连接信息
- `models`: chat / reasoning / embedding / reranker 模型参数
- `yiqi`: Agent 元信息
- `user`: 用户元信息
- `runtime`: 运行时端口、缓存与时区配置

### 模型配置说明

当前模型接入采用 OpenAI-compatible 接口风格。你可以在初始化向导中配置，或参考 `workspace/yiqi.example.json` 手动调整：

- `chat_model`
- `reasoning_model`
- `embedding_model`
- `reranker_model`

如果你使用不同供应商，只要其接口与当前调用方式兼容，通常可以通过 `base_url + api_key + model name` 的方式接入。

## 对外接口概览

当前公开的主要入口包括：

- `GET /`：前端页面
- `GET /health`：健康检查
- `WS /ws/chat`：聊天流式事件通道
- `POST /control/command`：控制命令入口

相关实现位置：
- `core/interface/web/router.py`
- `core/interface/control/router.py`
- `core/interface/gateway.py`

## 安全说明

公开仓库前后都应避免提交以下内容：

- `.env`
- `workspace/yiqi.json`
- 真实 API key / token / password
- 私钥、凭据文件、内部地址截图
- 包含敏感数据的 notebook 或调试产物

如果你发现安全问题，请不要直接公开披露，参见 `SECURITY.md`。

## 开源协议

本项目采用 [Apache License 2.0](./LICENSE)。

这意味着你可以在遵守协议的前提下自由使用、修改和分发本项目；同时该协议包含更明确的专利授权与责任边界，适合工程型项目持续公开协作。

## 贡献指南

欢迎通过 Issue 和 Pull Request 参与改进。

开始贡献前建议先阅读：
- [Contributing Guide](./CONTRIBUTING.md)
- [Security Policy](./SECURITY.md)
- [Code of Conduct](./CODE_OF_CONDUCT.md)

## 当前限制

- 配置初始化仍依赖交互式向导，暂未提供完整的无人值守初始化流程
- 当前更适合本地开发和实验性部署
- API 与前端交互协议仍可能继续收敛
- 公开文档仍在持续补充中
