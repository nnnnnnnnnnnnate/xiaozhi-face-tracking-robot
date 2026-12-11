# MOSS 本地服务源码

MOSS 人脸跟踪云台配套的四个本地服务。整机一键启动见 `deploy/` 的 `start-all.bat`。

## 服务一览
| 服务 | 端口 | 说明 | 来源 |
|------|------|------|------|
| `local-rag-api` | 8030 | 本地知识库(RAG):实现 RAGFlow 兼容的 `/api/v1/*` 接口,`fastembed + BAAI/bge-small-zh-v1.5`(ONNX 纯 CPU 嵌入),文档入库/召回,后台 `sqlite` | 本项目自研 |
| `mcp-endpoint-server` | 8004 | MCP 接入点网关:WebSocket `ws://<ip>:8004/mcp_endpoint/mcp/?token=…`,供多模块部署接入 | 上游 vendoring(`xinnan-tech/mcp-endpoint-server`) |
| `voiceprint-api` | 8005 | 声纹注册/识别接口,`MySQL` 存储声纹库 | 上游 vendoring(`xinnan-tech/voiceprint-api`) |
| `video-relay` | 8080 | 设备摄像头视频中继:设备以 WebSocket 连 `/stream` 推 JPEG 帧,浏览器 `/video` 看 MJPEG 实况 | 本项目自研 |

每个服务均含 `Dockerfile` 与 `docker-compose.yml`,可直接容器化;本地开发用 `conda` 环境 + `python main.py / start_server.py` 运行。

## 安全与纯净
- **不包含任何运行时环境**与模型权重(`venv`、`models/`、下载的嵌入模型等均未入库);
- 各服务的**本地覆盖配置 / API Key**(位于各自 `data/` 目录,如 `.local-rag.yaml`、`.voiceprint.yaml`)已被 `.gitignore` 排除,不随仓库发布;
- 已清理嵌套的 `.github` CI 流程与日志。

> `mcp-endpoint-server` 与 `voiceprint-api` 为上游开源项目快照;`local-rag-api` 与 `video-relay` 为本项目源代码。
