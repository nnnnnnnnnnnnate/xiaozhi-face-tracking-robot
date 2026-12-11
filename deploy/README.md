# MOSS 部署、数据库脚本、固件构建与文档

MOSS 人脸跟踪云台项目的部署编排脚本、数据库初始化、ESP32 固件构建脚本与交接/使用文档。

## 内容
```
deploy/
├─ start-all.bat / stop-all.bat         # 本地一套服务一键启停
├─ sql/enable_local_features.sql        # 启用四个功能开关 + 知识库(RAG)接线到本地(幂等)
├─ build_A.ps1 / build_flash.ps1 / build_iflash.ps1  # ESP32 固件构建/烧录(IDF)
├─ handover.md                          # 项目交接文档(含排障口诀、配置要点)
├─ 四功能使用文档.md                     # 四大功能使用说明
└─ README_RAGFLOW_DOCKER.md             # RagFlow Docker 部署补充
```

## 一键启动的启动顺序
`start-all.bat` 按依赖顺序拉起,并跳过已在运行的端口:

1. MySQL(3306) → Redis(6379)
2. manager-api(8002,Java 21 管理后台:`http://127.0.0.1:8002/xiaozhi/`,等就绪约 30s)
3. xiaozhi-server(8000/8003,`conda: xiaozhi-server`)
4. mcp-endpoint-server(8004) → voiceprint-api(8005,首次含模型加载约 40s)
5. local-rag-api(8030) → video-relay(8080)

> 服务本体在 `services/` 仓库;硬件(原理图/PCB)在 `hardware/` 仓库。

## 数据库脚本说明
`sql/enable_local_features.sql` 在 `xiaozhi_esp32_server` 库上、幂等可重跑:
- 打开四个功能开关:声纹识别 / 音色克隆 / 知识库 / MCP 接入点;
- 把知识库(RAG)模型配置 `RAG_RAGFlow` 的 `base_url` 指向本地 `local-rag-api`(8030),可在 `deploy/sql` 中修改对应 `api_key` 占位符后执行。

## 安全与纯净
- 文档 / SQL 中的**真实 API Key 已替换为 `<YOUR_XXX_KEY>` 占位符**,入库时不含任何明文密钥;
- 仓库只含部署编排与文档,**不含**运行时环境(jdk/maven/mysql/redis)、上游仓库快照与日志。

## 配套
- 固件编译产物与依赖由 IDF 构建生成,不入库;
- 配套目录：`hardware/`（硬件）、`services/`（服务）。
