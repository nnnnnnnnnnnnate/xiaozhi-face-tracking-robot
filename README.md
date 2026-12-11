# MOSS —— 基于 ESP32-S3 + 小智（xiaozhi）的人脸追踪机器人

在 **MOSS-550W-V3**（ESP32-S3-N16R8 + OV2640 + 双自由度步进云台 + 麦克风/功放）上运行
**xiaozhi 语音助手**，并叠加**完全离线的人脸检测与云台自动跟踪**；配套一套本地后端服务
（MySQL + Redis + manager-api + xiaozhi-server）与四个周边微服务。

设备能对话，也能「看着你说话」——摄像头在本地跑人脸检测，把目标偏移量换算成云台步进，
双向跟踪；画面可通过 WebSocket 回传到本地 `video-relay`，在浏览器里看 MJPEG 实况。

本仓库把该项目**原本分散在三个仓库**的内容（硬件、服务、部署）合并到一起：

| 目录 | 内容 |
| --- | --- |
| [`hardware/`](hardware/) | Altium 原理图与 PCB：供电（P1）、主控及外设（P2）、`PCB.pcbdoc` |
| [`services/`](services/) | 四个本地微服务源码（见下表） |
| [`deploy/`](deploy/) | 一键启停脚本、数据库脚本、ESP32 固件构建脚本、交接与使用文档 |

## 系统架构

```
┌──────────────────── 设备端（ESP32-S3） ────────────────────┐
│  xiaozhi 固件（对话 / ASR / LLM / TTS / OLED / 按键）        │
│  + 离线人脸检测（ESP-DL）+ 双轴步进云台跟随                  │
│  + OV2640 摄像头（JPEG 帧）                                 │
└───────────────┬──────────────────────────┬─────────────────┘
                │ WebSocket（音频/事件）    │ WebSocket（JPEG 帧）
                ▼                          ▼
      xiaozhi-server (8000/8003)      video-relay (8080)  → 浏览器 MJPEG
                │
                ▼
      manager-api (8002, 智控台)  ── 设备 OTA / 声纹 / 音色 / 知识库 / MCP 配置
                │
     ┌──────────┴───────────┬──────────────────┬──────────────────┐
     ▼                      ▼                  ▼                  ▼
 voiceprint-api(8005)  local-rag-api(8030)  mcp-endpoint(8004)  MySQL / Redis
```

## 本地服务

| 服务 | 端口 | 说明 | 来源 |
| --- | --- | --- | --- |
| `local-rag-api` | 8030 | 本地知识库：RAGFlow 兼容的 `/api/v1/*`，`fastembed + bge-small-zh-v1.5`（ONNX 纯 CPU），文档入库/召回，SQLite | 本项目自研 |
| `mcp-endpoint-server` | 8004 | MCP 接入点网关：`ws://<ip>:8004/mcp_endpoint/mcp/?token=…` | 上游 `xinnan-tech/mcp-endpoint-server` 快照 |
| `voiceprint-api` | 8005 | 声纹注册/识别，MySQL 存声纹库 | 上游 `xinnan-tech/voiceprint-api` 快照 |
| `video-relay` | 8080 | 设备推 JPEG 帧 → 浏览器 MJPEG 实况 | 本项目自研 |

每个服务都带 `Dockerfile` 与 `docker-compose.yml`，也可用 conda/venv 直接 `python main.py` 跑。

## 硬件

主控板为 **MOSS-550W-V3**：ESP32-S3-N16R8（16 MB Flash / 8 MB PSRAM）、OV2640、双轴步进云台、
麦克风与功放、OLED。

`hardware/` 下是 **Altium Designer** 工程，需用 AD 打开并自行导出 Gerber 去打样：

```
hardware/
├─ PCB.pcbdoc                    # 主控板 PCB
└─ Schematic1/
   ├─ P1_供电部分.schdoc          # 电源 / 供电
   ├─ P2_主控及外设.schdoc        # 主控与外围
   └─ 封面图.png                  # 封面
```

## 快速开始

1. **硬件**：用 Altium 打开 `hardware/PCB.pcbdoc`，导出 Gerber / BOM 打样。
2. **固件**：设备端基于 **xiaozhi 官方固件**（ESP-IDF），本仓库不复制第三方固件源码，
   只提供构建/烧录脚本 `deploy/build_A.ps1`、`deploy/build_flash.ps1`、`deploy/build_iflash.ps1`。
   > 这些脚本里的 `IDF_PATH` / `IDF_TOOLS_PATH` 是作者本机路径（`D:\esp\v6.0.2\esp-idf`），
   > 换机器时按自己的 ESP-IDF 安装位置改。
3. **后端**：MySQL(3306) + Redis(6379) + `manager-api`(8002) + `xiaozhi-server`(8000/8003)，
   管理后台 `http://127.0.0.1:8002/xiaozhi/`。
4. **四个服务**：按 `deploy/start-all.bat` 的顺序拉起，或分别用 `docker-compose up -d`。
5. **数据库**：`deploy/sql/enable_local_features.sql` 幂等执行，打开声纹 / 音色克隆 / 知识库 / MCP 四个开关。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [`deploy/handover.md`](deploy/handover.md) | **项目总交接文档**：完整时间线、排障口诀、配置要点、遗留事项（最长、最全） |
| [`deploy/四功能使用文档.md`](deploy/四功能使用文档.md) | 声纹 / 音色克隆 / 知识库 / MCP 四项功能的使用与接线 |
| [`deploy/README_RAGFLOW_DOCKER.md`](deploy/README_RAGFLOW_DOCKER.md) | 用 Docker 跑 RAGFlow 的补充说明 |
| [`services/README.md`](services/README.md) | 四个服务各自的职责、端口、依赖 |
| [`hardware/README.md`](hardware/README.md) | 硬件工程说明 |

## 项目状态（截至 2026-09-09，详见 handover.md）

| 项 | 状态 |
| --- | --- |
| 离线人脸检测 + 双轴云台跟踪 | ✅ 实测（约 10 fps，score 0.9~1.0） |
| 频繁重启 / EAPOL 崩溃 | ✅ 已根治，210 s 压力测试零重启 |
| 串口指令控制台（含 `stream 1/0`） | ✅ 实测 |
| 无线视频回传（设备 → video-relay → 浏览器） | ✅ 已实现，固件已编译未烧录 |
| 后端全套 + 设备激活 / OTA | ✅ 本机启动，设备 `activating → idle` |
| 语音对话端到端 | ⏳ 激活已通，ASR/LLM/TTS 待实唤醒验证 |
| 垂直轴上仰 | 🔍 疑似失步或机械上限，待定论 |
| 声纹 / 知识库 / MCP | ✅ 本地微服务接线完成 |
| 音色克隆 | ✅ 走火山云（seed-icl-1.0），待填 `appid` / `access_token` |

## 安全说明

- 仓库内**不含任何真实密钥**：`api_key`、数据库口令、`access_token` 等一律替换为
  `<YOUR_XXX>` 占位符；本地覆盖配置（`data/.local-rag.yaml`、`data/.voiceprint.yaml` 等）
  由 `.gitignore` 排除，需要你按 `deploy/四功能使用文档.md` 自行填写。
- `voiceprint-api/voiceprint.yaml` 里的数据库口令已置为 `<YOUR_DB_PASSWORD>`，请改成你自己的。
- 文档里出现的 `192.168.x.x` 是作者局域网示例，按实际环境替换。

## 第三方与许可

- `services/mcp-endpoint-server`、`services/voiceprint-api` 为上游开源项目快照，各自保留
  `LICENSE`；`local-rag-api`、`video-relay` 为本项目代码。
- `hardware/LICENSE` 为硬件工程随附许可。
- 设备端固件基于 [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)（小智），遵循其上游许可；
  本仓库仅提供构建脚本与集成说明。

## 致谢

- [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32) —— 语音助手固件底座
- [xinnan-tech](https://github.com/xinnan-tech) —— MCP 接入点与声纹服务
- RAGFlow / fastembed / BAAI bge 系列模型 —— 本地知识库
