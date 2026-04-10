# YiQi

开发中，功能和结构仍在调整。

文档暂未完成，后续补充。

## Docker 快速启动

当 `/app/workspace/yiqi.json` 不存在时，先进入交互式向导补全配置（models/runtime/user 等）。
基础设施连接（Neo4j/Qdrant）由环境变量注入，不在向导中配置。

1. 复制环境变量模板（可选修改 Neo4j 密码）。
2. 首次初始化（交互式向导，配置会写入项目根目录 `workspace/`）：

```bash
cp .env.example .env
mkdir -p workspace
docker compose run --rm yiqi
```
这一步只负责初始化，执行完成后容器会退出（`run --rm` 的预期行为）。

3. 正式启动完整服务栈（YiQi + Neo4j + Qdrant）：

```bash
docker compose up -d --build
```

服务地址：

- Web: `http://127.0.0.1:17170`
- Health: `http://127.0.0.1:17170/health`
- Neo4j Browser: `http://127.0.0.1:7474`
- Qdrant: `http://127.0.0.1:6333`

停止服务：

```bash
docker compose down
```
