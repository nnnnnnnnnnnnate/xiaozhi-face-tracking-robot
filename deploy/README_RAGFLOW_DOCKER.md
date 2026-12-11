# RAGFlow（Docker 版）安装说明 — 知识库「重方案」

> 本机已实现**轻方案**：`xiaozhi-local-services\local-rag-api`（RAGFlow 兼容，端口 8030，无需 Docker/GPU）。
> 本文是「重方案」：部署**官方 RAGFlow（Docker）**，适用于有 Docker 环境、需要完整 RAG 流水线（解析/切分/重排/图谱）的场景。
> 两条路的**接线完全相同**（都复用 RAGFlow `base_url` + `api_key` + `/api/v1/*` 协议），切换只需改 `base_url`。

## 前置条件

- Linux 或 Windows（Docker Desktop + WSL2），内存 ≥16GB，磁盘 ≥50GB
- 本机 **当前无 Docker**，下列命令需在 Docker 环境就绪后执行（可留作日后备用）

## 快速部署（CPU 版）

```bash
# 1) 内核参数（RAGFlow 依赖 Elasticsearch，需要提高 mmap 计数；WSL2 在 /etc/wsl.conf 之外另配）
sudo sysctl -w vm.max_map_count=262144
# 持久化：echo 'vm.max_map_count=262144' | sudo tee -a /etc/sysctl.conf

# 2) 拉取源码（github 被墙，走 ghproxy 镜像；任选其一）
#   https://ghproxy.net/https://github.com/infiniflow/ragflow.git
#   https://gh-proxy.com/https://github.com/infiniflow/ragflow.git
git clone https://ghproxy.net/https://github.com/infiniflow/ragflow.git
cd ragflow

# 3) 启动（CPU-only；首次会拉镜像、初始化若干分钟）
docker compose -f docker/docker-compose-base.yml up -d
# 若用 GPU 版：docker compose -f docker/docker-compose-gpu.yml up -d

# 4) 查看状态（等待 ragflow-server 就绪）
docker compose -f docker/docker-compose-base.yml ps
docker logs -f ragflow-server   # 出现 "Ctrl+C" 类监听提示即就绪
```

## 获取 RAGFlow 的 base_url 与 api_key

1. 浏览器打开 `http://<主机IP>:80`（默认 HTTP；HTTPS 为 443）
2. 注册/登录 → 右上角头像 → **API** → 新建 **API KEY**（记下该 key）
3. `base_url` = `http://<主机IP>:80`（管理后台到此地址）

## 切换到 RAGFlow 重方案（替换 local-rag-api）

| 位置 | 改法 |
|---|---|
| 智控台 → 模型配置 → RAG(RAGFlow) | `base_url` 改 `http://<主机IP>:80`，`api_key` 填 RAGFlow 的 API KEY |
| `xiaozhi-server\config.yaml` → `plugins.search_from_ragflow` | 同上改 `base_url` / `api_key` |

> 也可直接用 SQL（`xiaozhi-deploy\sql\enable_local_features.sql` 的启示）：
> `UPDATE ai_model_config SET config_json='{"type":"ragflow","base_url":"http://<主机IP>:80","api_key":"<RAGFlow API KEY>"}' WHERE id='RAG_RAGFlow';`

---

*与轻方案互斥：同一时刻只用一种。轻方案零依赖、开箱即用；重方案解析更强但吃资源（需 Docker + ES + 模型）。*