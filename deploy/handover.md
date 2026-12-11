# 项目总交接文档（整合版）

> 生成：2026-09-07 晚（整合 Dzc 下全部历史交接/说明/进度文档，原文件已删除，**本文档是唯一记录**）
> 按"以新盖旧"原则整合：内容冲突处以日期更新、状态更晚的源文档为准（冲突裁决记录见 §12.2）。
> 项目全程时间线见 §10 历史记录；接手先读 §1 总状态与 §11 遗留事项。

---

## 1. 项目一句话

在 **MOSS-550W-V3**（ESP32-S3-N16R8 + OV2640 + 双自由度步进云台 + 麦克风/功放）上运行 **xiaozhi 语音助手**，并叠加**完全离线的人脸检测与云台自动跟踪**功能；配套本地后端（MySQL + Redis + manager-api + xiaozhi-server）提供 OTA/激活/语音对话服务。

**当前总状态（2026-09-08 晚，在上方 9/7 基础上追加）：**

| 项 | 状态 |
|---|---|
| 人脸检测 + 双自由云台跟踪 | ✅ 移植完成并实测（10fps 稳定，score 0.9~1.0） |
| 频繁重启 / EAPOL 崩溃 | ✅ 已根治并 210 秒压力测试零重启（板上固件 `b66962a68`） |
| 串口指令控制台 | ✅ 完成并实测（手工云台指令保留；9/9 新增 `stream 1/0` 无线推流指令） |
| USB 串口视频流 | ❌ 已删除（9/9：有线 → 无线回传改造） |
| 无线视频回传 | ✅ 9/9 实现（设备 WS 推流 → video-relay:8080 → 浏览器 MJPEG），已编译未烧录 |
| 后端全套 + 设备激活 | ✅ 本机已启动，设备 `activating → idle`，OTA 200 |
| 语音对话端到端 | ⏳ 激活流程已通，ASR/LLM/TTS 待用户实际唤醒验证 |
| 垂直轴上仰失效 | 🔍 定位到物理层（疑似 6ms/步失步或机械上限），待三速度目视定论 |
| 低置信度考察期逻辑 | ✅ 已实现，未实测 |
| start-all.bat 一键启动 | ✅ 括号块 bug 已修复（9/7 夜），四个服务可全部拉起；服务需**双击** bat 启动 |
| OLED 电池条 / 充电闪电 | ✅ 9/8 新增 `compact_wifi_display` 子类完成并实测 |
| 黑屏 + 复位循环（taskLVGL 栈溢出） | ✅ 9/8 根治（6144→16KB），已实测 |
| 静态无人脸电机发热 | ✅ 9/8 根治（无人脸 3s 释放线圈），**待实测确认** |
| 电机提速 / 顿挫 / 过冲 | ⏳ 9/8 P2 连续流式 + 距离自适应已烧录，**待实测**（见 §11-7） |

**四功能本地化（后端子功能开关，2026-09-09 追加，接线详见 §7.2）：**

| 功能 | 状态 |
|---|---|
| 声纹识别 | ✅ 本地微服务 voiceprint-api(8005) + config.yaml/智控台接线完成 |
| 音色克隆 | ✅ 保留火山云克隆（seed-icl-1.0），功能开关已开，待填 appid/access_token |
| 知识库 | ✅ 轻方案 local-rag-api(8030, RAGFlow 兼容) 端到端验证通过 + 接线完成 |
| MCP 接入点 | ✅ 本地微服务 mcp-endpoint-server(8004) + 接线完成 |

> 四项功能开关已在 `sys_params` 全部置 `enabled=true`；生效需重启 manager-api 与 xiaozhi-server（见 §11-8）。

---

## 2. 目录结构

| 路径 | 角色 |
|---|---|
| `Dzc\xiaozhi\` | **主项目**：xiaozhi v2.4.0 固件（已并入 object_detect 模块、串口控制台、视频流等全部改动） |
| `Dzc\xiaozhi-deploy\` | 后端部署：`start-all.bat`（MySQL 3306 + Redis 6379 + manager-api 8002 + xiaozhi-server 8000/8003），含 jdk/maven/mysql/redis/upstream-repo |
| `Dzc\xiaozhi-server\` | xiaozhi-esp32-server Python 源码（conda 环境 `xiaozhi-server`，config.yaml） |
| `Dzc\esp-who-master\` | **历史阶段**：esp-who 裁剪版，独立人脸检测模块。检测能力已移植进 xiaozhi，此目录现仅作参考/回溯（git 快照 `018b4ba` 可恢复被删内容） |
| `Dzc\Headware_Information\` | 硬件文档：引脚表 / 接口与节点 / 电源约束（内容已并入本文 §3） |
| `Dzc\requirement.md` | 移植需求原始定义（已实现，见 §4） |
| `Dzc\xiaozhi-local-services\` | **四功能本地微服务**：`mcp-endpoint-server`(8004) / `voiceprint-api`(8005) / `local-rag-api`(8030, RAGFlow 兼容知识库) |
| `Dzc\xiaozhi-deploy\sql\` | 功能开关接线 SQL（`enable_local_features.sql`，幂等） |
| `Dzc\xiaozhi-deploy\README_RAGFLOW_DOCKER.md` | 知识库「重方案」：官方 RAGFlow(Docker) 部署说明 |

---

## 3. 硬件平台：MOSS-550W-V3（引脚/接口/电源，勿改）

### 3.1 引脚总表

| 功能 | 信号 | GPIO | 固件宏 |
|---|---|---:|---|
| Boot 按键 | BOOT_BTN | GPIO0 | `BOOT_BUTTON_GPIO` |
| I2C SCL（OLED+摄像头 SCCB） | I2C_SCL | GPIO1 | `DISPLAY_SCL_PIN` |
| I2C SDA | I2C_SDA | GPIO2 | `DISPLAY_SDA_PIN` |
| **步进移位时钟** | SMO_SHCP | **GPIO3** | `MOSS_STEPPER_SHCP_GPIO` ⚠️ 红线 |
| 步进锁存时钟 | SMO_STCP | GPIO4 | `MOSS_STEPPER_STCP_GPIO` |
| 步进串行数据 | SMO_DS | GPIO5 | `MOSS_STEPPER_DS_GPIO` |
| USB 充电检测 | USB_CHG | GPIO6 | `MOSS_USB_CHG_GPIO` |
| WS2812 2020/1313 灯带 | WS2812_1313 | GPIO7 | `MOSS_LED_2020_GPIO` |
| 电池 ADC | VBAT_ADC | GPIO8 / ADC1_CH7 | `MOSS_VBAT_ADC_GPIO` |
| 喇叭 LRCK | SPK_LCK | GPIO9 | `AUDIO_I2S_SPK_GPIO_LRCK` |
| 喇叭 BCLK | SPK_BCK | GPIO10 | `AUDIO_I2S_SPK_GPIO_BCLK` |
| 喇叭 DATA | SPK_DOUT | GPIO11 | `AUDIO_I2S_SPK_GPIO_DOUT` |
| 麦克风 SCK | MIC_SCK | GPIO12 | `AUDIO_I2S_MIC_GPIO_SCK` |
| 麦克风 DATA | MIC_DIN | GPIO13 | `AUDIO_I2S_MIC_GPIO_DIN` |
| 麦克风 WS | MIC_WS | GPIO14 | `AUDIO_I2S_MIC_GPIO_WS` |
| 摄像头 PCLK | CAM_PCLK | GPIO15 | `MOSS_CAMERA_PCLK_GPIO` |
| 摄像头 D4 | CAM_D4 | GPIO16 | `MOSS_CAMERA_D4_GPIO` |
| 摄像头 D6 | CAM_D6 | GPIO17 | `MOSS_CAMERA_D6_GPIO` |
| 摄像头 D5 | CAM_D5 | GPIO18 | `MOSS_CAMERA_D5_GPIO` |
| 摄像头 XCLK(20MHz) | CAM_XCLK | GPIO21 | `MOSS_CAMERA_XCLK_GPIO` |
| 摄像头 VSYNC | CAM_VSYNC | GPIO38 | `MOSS_CAMERA_VSYNC_GPIO` |
| 摄像头 HREF | CAM_HREF | GPIO39 | `MOSS_CAMERA_HREF_GPIO` |
| 摄像头 D7 | CAM_D7 | GPIO40 | `MOSS_CAMERA_D7_GPIO` |
| 摄像头 D3 | CAM_D3 | GPIO41 | `MOSS_CAMERA_D3_GPIO` |
| 摄像头 D0 | CAM_D0 | GPIO42 | `MOSS_CAMERA_D0_GPIO` |
| 摄像头 D1 | CAM_D1 | GPIO45 | `MOSS_CAMERA_D1_GPIO` |
| 摄像头 D2 | CAM_D2 | GPIO46 | `MOSS_CAMERA_D2_GPIO` |
| 摄像头 PWDN | CAM_PWDN | GPIO47 | `MOSS_CAMERA_PWDN_GPIO` |
| WS2812 4020 灯带 | WS2812_4020 | GPIO48 | `MOSS_LED_4020_GPIO` |

保留不可改：GPIO19/20=USB，GPIO26=PSRAM CS，GPIO27-32=Flash，GPIO33-37=PSRAM，GPIO43/44=UART0。

**⚠️ GPIO3 = 步进电机时钟脚（esp32_s3_eye BSP 里原是 LED），绝不可当 LED 操作——红线。**
摄像头为**正装**：hflip=0 / vflip=0。EN 复位脚留 `GPIO_NUM_NC`；`CAM_LDO_CE` 板上上拉无 GPIO。

### 3.2 外设接口

- **0.96" OLED**（H4，I2C 0x3C，SSD1306/SSD1315 兼容）：SDA/SCL/3V3/GND
- **数字麦克风**（H2/H3）：MIC_DIN/SCK/WS + MIC_L/R（下拉=左声道，上拉=右声道）
- **功放 NS4168**（+5V）：LRCLK=SPK_LCK、BCLK=SPK_BCK、SDATA=SPK_DOUT，喇叭接 CN5/J2
- **WS2812**：H5（1313，3 灯）/ H6（4020，2 灯），+5V 供电；高亮度可能超 USB/电池限额，实际使用建议限幅
- **步进电机**：74HC595D 移位（DS/STCP/SHCP）→ ULN2003 ×2 → U9/CN3、U11/CN4，各带 +5V
  - **实物映射：CN4 = 水平 pan 轴，CN3 = 垂直 tilt 轴**；固件 pan→Q4-Q7（motor 1），tilt→Q0-Q3（motor 2）
  - 一相励磁波序，每次动作后释放输出（限制发热/耗电）
- **AI 视觉模块**（U13/H1，20 针）：OV2640，模块上 LDO 出 2.8V/1.5V，SCCB 复用 I2C_SDA/SCL

### 3.3 电源要点

- 轨：VBATT（电池+摄像头 LDO 输入+电压检测）、USB_5V（充电检测分压）、+5V（步进/功放/WS2812）、3V3（S3/OLED/I2C）、2.8V/1.5V（OV2640）
- 电池检测 100k/100k 分压（3.0~4.2V → ADC 1.5~2.1V），**当前为原始 ADC 读数，未做实测校准**，准确电量需真机标定

---

## 4. 功能规格与实现（xiaozhi 主项目，最新状态）

### 4.1 人脸检测与跟踪（requirement.md 已全部实现）

- 模型 `espressif/human_face_detect 0.4.2`（MSRMNP_S8_V1，160×120 输入，~40-60ms/帧），QQVGA RGB565 采集，10fps
- `object_detect` 作为与 led/motor 平级的功能模块（`main/object_detect/`），CPU1 固定运行检测任务（优先级 3，栈 16KB），离线高优先级（板级构造即启动，不等联网/OTA）
- **多人择优**：score（±0.01 容差）> bbox 面积（远近代理）> 距视野中心距离平方
- **开机寻人扫描**：启动后水平轴 360° 扫描（每步 30°，delay 4ms），检出即中断进入跟随；13 秒实测检出并跟随
- **低置信度考察期**（9/7 新增，未实测）：阈值 55→40；初次检出 <0.6 进考察期，任一帧 raw best ≥0.7 通过；持续居中 5s 仍 <0.7 则丢弃并抑制 3s。预期现象：假目标周期性"跟踪→丢弃→再捕获"
- 摄像头仲裁：`YieldCamera/ReturnCamera` 事件组握手，init/deinit 始终在检测任务上下文（`moss_camera.h` 的 SetCameraYieldHooks）
- NVS 磨损防护：跟踪路径位姿保存限流 10 秒一次

### 4.2 开机自检（已验证 9/7）

- boot+45s：JPEG 拍照自检（SOI/EOI 校验，`Camera self-test: JPEG OK, 13241 bytes`）
- boot+60s：倾角三步测试（下俯 10° → 慢仰 20° → 回位），日志 `Tilt self-test step1/2/3 ... done`
- 视频流运行期间自检整体跳过（守卫）

### 4.3 串口指令控制台（COM3，115200，`\n` 结尾）

COM3 是 S3 **原生 USB-Serial-JTAG**（UART0 RX GPIO44 物理未接线，从 UART0 读永远收不到——v1~v3 控制台全因此失败，v4 改 `usb_serial_jtag_read_bytes` 后可用）。

```
up <deg> [ms] / down <deg> [ms]   垂直上仰/下俯（up = tilt 负向）
left/right <deg> [ms]             水平转动
move <pan> <tilt> [ms]             绝对角度
pose                              打印位姿 JSON
track 0/1                         关/开人脸跟踪（手动控制前先关）
```

每步延时 clamp 2–50ms，跟踪默认 6ms/步。**打开串口必触发 DTR 复位（rst:0x15），正常现象**。

### 4.4 视频流（有线已删，无线回填 9/9）

> **已删除 USB 串口视频流**：`VideoStreamTask`/`WriteVideoAll`/`video 1/0` 指令/三态状态机/`kVideoMagic` 帧协议 全部移除。相机自检不再被视频流守卫跳过，现总是执行。

**无线回传（9/9 实现，编译通过，待烧录实测）**：
- **协议/传输**：设备复用既有 `WebSocket` 抽象（`CreateWebSocket(2)`），`Connect` 到 video-relay 的 `/stream`，**每帧 = 一个 WS binary 帧 = QVGA JPEG**（比原来的 A5 5A 魔数头更简单：WS 帧自带边界）。⚠️ `WebSocket::Send` 单帧上限 65535B → 推流固定 QVGA，帧 `>65000` 丢弃。
- **触发（方案 1：串口指令）**：`stream 1 [fps] / stream 0`（fps clamp 1–15，默认 8）。host 从语音 websocket 配置同主机解析，仅换端口 8080（常量 `kMossVideoRelayPort`）。
- **边看边跟踪**：流期间检测任务让位（paused），流任务用 `DetectOnJpegFrame` 照常跑检测+云台（能力保留已兑现）。
- **服务端**：`xiaozhi-local-services/video-relay/`（conda env `video-relay`，仅 aiohttp），WS `/stream` 收帧 → 缓存最新帧并广播 → `/video`(MJPEG) 与 `/`(HTML `<img>`) 给浏览器；`/health` 探活。端口 8080，并入 start/stop-all.bat。
- **调用**：烧录后 `stream 1 8` → 浏览器开 `http://192.168.3.240:8080/` 实时看；`stream 0` 停、检测恢复；断连 ~4 秒自动止损。

### 4.5 MCP 工具（语音侧等价指令）

`self.moss.pose.nudge {up_degrees:N}`、`self.moss.pose.move_by/move_to {tilt_...}`、`self.moss.stepper.move {motor:1=pan/2=tilt, steps:N}`、`self.moss.object_detect.status/set_enabled/set_params`、`self.moss.camera.set_orientation/capture/sleep`、`self.moss.tracking.update`、`self.camera.take_photo` 等。

---

## 5. 根因级调试记录（四个已根治的 bug + 一个伪崩溃）

1. **RGB 帧读到陈旧缓存**：esp32-camera EDMA 直写 PSRAM 只对 JPEG 做 cache 失效。修复：`fb_get` 后自行 `esp_cache_msync`（M2C|INVALIDATE），**必须 64 字节对齐**（S3 D-cache line；32 对齐会被拒绝且失效未执行）。
2. **WiFi 连接期 StoreProhibited**：检测任务栈 6KB 溢出（TrackPeople→NVS 调用链深）。修复：栈 6KB→16KB。
3. **跟踪高频 NVS 写磨损 flash**：每帧保存位姿（最高 10Hz）。修复：`persist` 参数限流 10 秒。
4. **频繁重启根因（2026-09-02 根治，本次 9/7 复核验证）**：cam_hal 帧缓冲仅 16 字节对齐，`esp_cache_msync(INVALIDATE)` 按 64 字节整行取整后**向前越界 32~48B 覆盖相邻堆块 TLSF 元数据**，脏 cache 行被丢弃 → 堆破坏 → 崩溃在稍后密集分配时刻（WiFi EAPOL/模型加载）滞后爆发。修复：`cam_hal.c` 帧缓冲按 D-cache line（64B）对齐分配（日志验证 `Frame[0]: Offset: 64`）。**用户再遇"频繁重启"：确认固件是 9/2 以后编译的（旧构建 `5d464b1e6` 及更早必崩）。**
5. **伪崩溃教训**：`HEAP_POISONING_COMPREHENSIVE + HEAP_TASK_TRACKING` 同开在双核高并发下自身致崩（IntWDT，崩溃点在摄像头初始化前的路径），其崩溃不代表应用堆破坏。**勿再同时开启这两项做长时间运行**（已回退）。

另有：FB-OVF 丢帧洪泛 → `CONFIG_CAMERA_PSRAM_DMA=y`（EDMA）根治；vTaskDelayUntil 连发 → elapsed 补差延时；RTS 脉冲复位无效 → 用 esptool `--after hard-reset`。

---

## 6. 运行环境与工具速查

| 项 | 值 |
|---|---|
| 串口 | COM3 = S3 原生 USB-Serial-JTAG（VID_303A PID_1001）。开串口会复位芯片 |
| ESP-IDF | v6.0.2：`D:\esp\v6.0.2\esp-idf`，工具链 `C:\Espressif\tools`（EIM 布局） |
| 编译 | PowerShell：`Remove-Item Env:MSYSTEM; . 'C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1'; idf.py build`（从 Git Bash 起必须先删 MSYSTEM；代理 127.0.0.1:7897 会杀组件下载 TLS，需 `no_proxy=*`） |
| 烧录 | 同上环境 `idf.py -p COM3 flash`；硬复位：IDF venv esptool `--before default-reset --after hard-reset chip-id` |
| 读串口 Python | **必须用** `C:\Users\123\AppData\Local\Python\bin\python`（只有它有 pyserial；Miniconda 的 python 没有） |
| 辅助脚本 | `%TEMP%\serial_listen.py`（监听+重连）、`serial_repro.py`、`serial_stress.py`；`xiaozhi\scripts\video_monitor.py`；`~/.claude/projects/C--Users-123-Documents-Dzc/` 下 `idf_build.ps1`/`read_serial.py`/`send_serial.py` |
| 板上固件 | `b66962a68`（9/7 编译，正式配置+加固，已验证稳定） |
| 注意 | VSCode ESP-IDF 插件 Monitor 独占 COM3，命令行调试前先关闭；`taskLVGL` 历史最低栈余量仅 552B |

---

## 7. 后端（本机，2026-09-07 晚已启动并验证）

> 旧结论"OTA 服务器 192.168.3.3:8002 未运行属既有环境状况"（PROGRESS.md §9）**已作废**——那是公司 OA 机器（RuoYi 框架，任意路径回 401，勿被误导）。后端一直应跑在本机。

| 组件 | 端口 | 说明 |
|---|---|---|
| MySQL 8.0.28 | 3306 | `xiaozhi-deploy\mysql\` |
| Redis | 6379 | `xiaozhi-deploy\redis\` |
| manager-api（Java 21） | **8002** | 管理后台 `http://127.0.0.1:8002/xiaozhi/` + 设备 OTA `http://192.168.3.240:8002/xiaozhi/ota/` |
| xiaozhi-server（Python，conda） | 8000 / 8003 | WebSocket `ws://192.168.3.240:8000/xiaozhi/v1/` / HTTP |
| mcp-endpoint-server（Python，conda） | 8004 | MCP 接入点 `ws://局域IP:8004/mcp_endpoint/mcp/` |
| voiceprint-api（Python，conda） | 8005 | 本地声纹服务（说话人注册/比对） |
| local-rag-api（Python，conda） | 8030 | 本地知识库（RAGFlow 兼容 `/api/v1/*`，见 §7.2） |
| video-relay（Python，conda `video-relay`,aiohttp） | 8080 | 无线视频中继：WS `/stream` 收设备帧 → 缓存/广播 → `/video`(MJPEG) `/`(HTML) 给浏览器；见 §4.4 |

**启动**：双击 `xiaozhi-deploy\start-all.bat`。~~从 Git Bash 经 `cmd //c` 调该 bat 会因中文编码解析失败~~ **（9/7 夜更正）**：bat 可正常从 cmd / Git Bash 以全路径调用（`cmd /c C:\...\start-all.bat`）；之前"窗口不弹出"的真正原因是 bat 内括号块 bug（见下），已修复。

**⚠️ start-all.bat 括号块 bug（9/7 夜已修复）**：`else (...)` 块内的 `echo` 文本含裸 `)`（当时写的是 `(conda 环境 xiaozhi-server)`）会提前闭合代码块，cmd 报 `... was unexpected at this time` 中断——xiaozhi-server 的 `start` 永不执行、窗口不弹出，且主窗口一闪而过不易察觉。已把该行改成方括号。**教训：bat 括号块内的 echo 文本禁用裸 `)`，与"`:label` 不能放进括号块"同类坑。**

**⚠️ 排障口诀——xiaozhi-server 窗口反复刷 `POST /config/server-base 异步请求失败`（10 秒 × 6 次重试）**：= manager-api(8002) 不在线。xiaozhi-server 启动时（导入阶段）必须从 manager-api 拉到基础配置（`data\.config.yaml` 的 url `http://127.0.0.1:8002/xiaozhi` + secret），6 次重试耗尽后 `httpx.ConnectError` 直接退出。该 secret 已验证有效、配置无问题；bat 的顺序保证（先等 8002 就绪再起 python）也是对的。**不要从 Claude 后台 shell 拉服务**——进程会随后台任务结束被连带杀掉，表现为"起了又莫名全死"。

**验证**：`netstat` 看 3306/6379/8000/8002/8003 监听；curl 模拟设备 POST（**必须带 Device-Id 头**，裸 POST 返回 500）：

```
curl -X POST -H "Content-Type: application/json" -H "Device-Id: a4:cb:8f:f3:4c:50" \
  http://192.168.3.240:8002/xiaozhi/ota/   # 应返回 websocket url + token
```

**⚠️ 排障新增（9/9 夜深，同 §10-晚间）：「8002 控制台进不去 + 硬件连不上后端」** —— 根因与恢复到 §10「晚间・四服务掉线与恢复」（manager-api+xiaozhi-server 曾被当**后台任务**拉起、任务/会话清理时随之中断；起 xiaozhi-server 的 opus/activate 坑）。口诀：
- `netstat` 查 8002/8000/8003：**8002 无 java 监听 = manager-api 倒**；而 **xiaozhi-server 启动时须先测控台拉 server-base 配置、拉不到 6 次重试后即退出** → 两者一起掉线（顺序：先等 manager-api 就绪再起 xiaozhi-server）。恢复命令见 §10-晚间。
- **验 OTA 务必带 JSON body**；裸 POST（无 body）返回 `{"code":500,"msg":"服务器内部异常"}` 是**预期**（该端点 `@RequestBody` 强读 body，空 body→`HttpMessageNotReadableException: ...I/O error while reading input message / Stream closed`），**勿误判为后端故障**；带 body 即正常返回 `websocket.url`+`token`。

**9/7 晚实测**：设备硬复位后 `Ota: Current is the latest version` → `activating → idle`，无 cloud_off 告警。语音对话（ASR/LLM/TTS）待用户实际唤醒验证。

xiaozhi-server Python 环境：conda env `xiaozhi-server`（Python 3.10，torch 2.2.2 CPU 版 + ffmpeg conda 安装——见历史计划文档，已执行完成）。config.yaml 在 `xiaozhi-server\`。

### 7.1 上游服务端项目要点（源自 xiaozhi-esp32-server 官方 README，完整部署文档见 `xiaozhi-deploy\upstream-repo\docs\`）

- 项目：`xinnan-tech/xiaozhi-esp32-server`（小智后端服务，Python + Java + Vue），为 78/xiaozhi-esp32 提供后端，按小智通信协议实现，支持 MQTT+UDP、WebSocket、MCP 接入点、声纹识别、知识库（RAG）
- 两种部署方式：**最简化安装**（仅 xiaozhi-server，数据存配置文件，FunASR 需 2 核 4G）/ **全模块安装**（本项目采用：manager-api + 数据库，FunASR 需 4 核 8G）——对应 docs/Deployment.md 与 docs/Deployment_all.md
- 推荐配置组合：**入门全免费**：FunASR(本地) + glm-4-flash(智谱) + EdgeTTS(微软) + function_call + mem_local_short；**流式配置**（快约 2.5 秒）：XunfeiStreamASR + qwen-flash + HuoshanDoubleStreamTTS
- 支持面：LLM 任何 openai 兼容接口（百炼/火山/DeepSeek/智谱/Gemini/讯飞 + ollama/dify/coze…）；ASR 本地 FunASR/SherpaASR；TTS 本地 FishSpeech/GPT_SOVITS/Index-TTS 或多家云 API；VAD 本地 SileroVAD
- 测试工具：`main/digital-human` 的音频交互页（`python start.py` 后访问 127.0.0.1:8006）；`performance_tester.py` 测 ASR/LLM/TTS 各环节耗时
- ⚠️ 上游自述：项目未通过网络安全测评，勿在生产/公网裸奔使用

### 7.2 四功能本地化（声纹 / 音色克隆 / 知识库 / MCP 接入点，2026-09-09）

把智控台四个功能开关「本地化」落地。总体方针：**零改动 manager-api/xiaozhi-server 源码**，靠「本地微服务 + 配置/DB 接线」完成——RAGFlow 适配器（`RAGFlowAdapter`/`RAGFlowClient`）与 `search_from_ragflow` 插件本就内置，只需把它们的 `base_url` 指向本地兼容服务即可。

**功能开关**：四项开关存在 `sys_params` 表 `system-web.menu`（param_value 为 JSON，`features.*.enabled`）。已用 `xiaozhi-deploy\sql\enable_local_features.sql` 把 voiceprintRecognition / voiceClone / knowledgeBase / mcpAccessPoint 全置 `true`（VAD/ASR 保持；addressBook 不在范围）。

| 功能 | 落地方式 | 端口/地址 | 接线 |
|---|---|---|---|
| 声纹识别 | 本地微服务 `voiceprint-api`（说话人注册/比对） | 8005 | `config.yaml`→`voiceprint.url`；说话人由智控台下发 |
| 音色克隆 | **保留火山云**：智控台 `voiceclone` 模块调火山 `https://openspeech.bytedance.com/api/v1/mega_tts/audio/upload`（声音复刻 seed-icl-1.0） | 云 API | 模型配置 `TTS_HuoshanDoubleStreamTTS`(type=`huoshan_double_stream`) 填 `appid`+`access_token`（见 §11-9） |
| 知识库 | 轻方案：本地 `local-rag-api`（RAGFlow 兼容，fastembed `BAAI/bge-small-zh-v1.5` CPU 嵌入 + SQLite） | 8030 | `ai_model_config.RAG_RAGFlow` 已指 8030；`config.yaml` `search_from_ragflow` 已指 8030 并启用 |
| MCP 接入点 | 本地微服务 `mcp-endpoint-server` | 8004 | xiaozhi-server 侧 MCP 回吐 `ws://…:8004/mcp_endpoint/mcp/` |

**local-rag-api 关键点**（`xiaozhi-local-services\local-rag-api\`）：
- 暴露 RAGFlow 兼容端点 `/api/v1/{health,datasets,datasets/{id}/documents,datasets/{id}/chunks,retrieval}`，返回 `{"code":0,"data":...}` 信封——manager-api 的 `RAGFlowAdapter` 与 xiaozhi-server 的 `search_from_ragflow.py` **原样复用，不改源码**。
- 嵌入 `BAAI/bge-small-zh-v1.5`（fastembed + ONNX，纯 CPU，512 维）；存储 SQLite 元数据 + numpy float32 向量 BLOB，余弦相似度召回。
- 配置 `data\.local-rag.yaml`：`rag.api_key=<YOUR_RAG_FLOW_API_KEY>`、port 8030。**此 key 与 manager-api `RAG_RAGFlow` / `config.yaml` 三处必须一致**。
- 端到端已验证：health/建库/传文档/文档列表/召回(similarity 0.708)/切片列表 全绿（见 §10 09-09）。
- 重方案备选：`xiaozhi-deploy\README_RAGFLOW_DOCKER.md`（官方 RAGFlow Docker，需 Docker，本机暂无）。

**接线三处（已改）**：
1. `xiaozhi-server\config.yaml`：`plugins.search_from_ragflow` base_url=`127.0.0.1:8030`、api_key 填入、dataset_ids 留空（建库后填）；`function_call.functions` 中 `search_from_ragflow` 已取消注释。
2. DB `ai_model_config.RAG_RAGFlow`：config_json 指 `http://127.0.0.1:8030` + key。
3. 启动脚本 `start-all.bat`/`stop-all.bat`：加入 local-rag-api(8030)（8004/8005 已在此前加入）。

**生效方式**：xiaozhi-server 改 config.yaml 后**必须重启**（启动时读一次）。manager-api 读这些配置走 Redis 缓存（`sys:params` hash 与 `model:data:*`），9/9 实测相关键（`system-web.menu`/`server.mcp_endpoint`/`server.voice_print`/`RAG_RAGFlow`）均未进缓存 → 改 DB 后**下一次请求即现读生效，无需重启 manager-api**；若遇诡异旧值，`stop-all.bat → start-all.bat` 重启仍是最稳兜底。

---

## 8. 代码结构（xiaozhi 主项目改动清单）

| 文件 | 改动 |
|---|---|
| `main/object_detect/object_detect.h/.cc` | ObjectDetect 模块（检测+跟踪+扫描+考察期；解码缓冲 153600B VGA@1/2 加固）；**9/9 保留 `DetectOnJpegFrame` 待无线推流复用** |
| `main/boards/bread-compact-wifi/moss_camera.h/.cc` | SetCameraYieldHooks、ReleaseCameraLocked、SetFrameSize（无线复用保留） |
| `main/boards/bread-compact-wifi/compact_wifi_board.cc` | 模块挂载、MCP 工具、45s 拍照自检、60s 倾角自检、串口控制台；**9/9 删有线 VideoStreamTask；加 `WirelessVideoStreamTask`(WS id=2,QVGA,DetectOnJpegFrame) + `stream 1/0` 指令 + `ExtractWsHost`/`kMossVideoRelayPort`** |
| `main/motor/moss_pose_controller.h/.cc` | persist 参数、NVS 限流、track 诊断日志；**`StepDelayUs` 对称加减速斜坡**（9/8 去硬停） |
| `main/boards/bread-compact-wifi/compact_wifi_display.h/.cc` | **新增（9/8）**：`OledDisplay` 子类，右下顶部电池条 + 充电闪电（黑底白显，前景/底色镂空） |
| `main/display/oled_display.cc` | **`port_cfg.task_stack` 6144→16KB（taskLVGL 栈溢出根因，勿回退）**；`SetupBatteryIcon` 委托子类 |
| `main/object_detect/object_detect.h/.cc` | **9/8 追加**：无人脸超时释放保位线圈（`kNoFaceHoldFrames=30`）；去 settle 死区 P2 流式（`kStableFramesToMove→1`）；距离自适应接近区（`kApproachZonePx=80`，近中心慢速 + `max_delta≤2°`） |
| `managed_components/espressif__esp32-camera/driver/cam_hal.c` | **帧缓冲 64B 对齐（根因修复本体，勿回退）** |
| `main/CMakeLists.txt` / `main/idf_component.yml` | object_detect 源码/依赖（human_face_detect 0.4.2）、`esp_driver_usb_serial_jtag` |
| `partitions/v2/16m-ota5m.csv` | 5MB OTA×2 + 5.875MB assets（esp-dl+模型后 app 恰需 5MB） |
| `sdkconfig` | 自定义分区表 + `CONFIG_CAMERA_PSRAM_DMA=y`；堆投毒/任务跟踪已回退 |
| `main/application.cc:268-269` | 每 10s 任务 CPU/栈/内存打印（性能观测用） |
| `scripts/video_monitor.py` | PC 端视频流监视器（**9/9 随有线视频流删除已弃用**，无线回传后由服务端侧替代） |

关键实现细节：RGB 帧字节序为**大端**（OV2640 DVP 原始数据，DL_IMAGE_PIX_TYPE_RGB565BE，LE 零检出）；默认参数 score 40%、pan FOV 66°、tilt FOV 50°、死区 12/9px、max_delta 10°、gain 70%、delay 6ms、fps 10；心跳日志每 5s `hb: X.X fps, faces N`。

---

## 9. 历史沿革（esp-who-master 阶段，已被移植取代）

> 本节保留旧 HANDOVER/PROGRESS 的仍有效信息，供独立运行或回溯参考。

- **做了什么**：把乐鑫 esp-who 裁剪到只剩 `object_detect`（人脸检测）与 `human_face_recognition`（人脸识别，构建通过未烧录）两个示例，适配 MOSS-550W-V3。git 快照：`018b4ba`（精简前全量，可 `git checkout 018b4ba -- <路径>` 恢复）→ `89fafc0`（精简后）。
- **独立构建**（仅历史参考）：`cd examples\object_detect && idf.py -B build_s3_eye set-target esp32s3 -DSDKCONFIG_DEFAULTS=sdkconfig.bsp.esp32_s3_eye && idf.py -B build_s3_eye build flash monitor`。依赖钉死：`esp32_s3_eye 6.0.0`（新版无 bsp_button.c，MOSS 引脚补丁会失败）、`human_face_detect 0.4.2`。MOSS 引脚重映射靠 `tools/patches/moss_pin_map_esp32_s3_eye.patch`（组件管理器重拉自动重打）。
- **示例用法**（无 LCD，结果走 UART0）：object_detect 上电即检测，检出时打印 `detect: N, bbox: [...]`（无人时静默属正常）；hfr 用 BOOT 键交互——单击识别、双击注册、长按删除最后特征；若接 LCD，`app_main()` 里改调 `run_detect_lcd()`。
- `set-target` 坑：`-D` 参数对 idf.py 扩展回调不可见，需同时设 `SDKCONFIG_DEFAULTS` / `IDF_TARGET` 环境变量兜底；首次依赖解析需联网，之后 lock 文件离线可用。
- **独立模块性能基线**（融合预算参考，xiaozhi 版已变化）：Detect CPU1 92%、内部 RAM 空闲 236KB、PSRAM 堆 4.95MB（XIP ~2.7MB）。当前 xiaozhi 集成版实测：object_detect 任务 CPU ~19-24%（与音频等共存）、SRAM 空闲 ~90KB 稳定。
- **架构决策（仍有效）**：移植时只取检测模型与逻辑，不移植 esp-who 摄像头栈（esp_video/V4L2 + s3_eye BSP 与 xiaozhi DVP 引脚冲突），复用 xiaozhi 的 esp32-camera v2.1.7 驱动。

---

## 10. 历史记录（项目全程时间线）

### 2026-08-21　硬件文档阶段
依据原理图（`Headware_Information\sch.zip`）整理出引脚总表、接口与节点、电源约束三份硬件文档（内容即本文 §3），确立红线：GPIO3 为步进电机时钟、正装摄像头 hflip/vflip=0、CN4=pan / CN3=tilt 实物映射。

### 2026-08-31　esp-who 裁剪适配阶段
- fork 乐鑫 esp-wo → 裁剪到只剩 `object_detect`（人脸检测）与 `human_face_recognition`（人脸识别）两示例；git 快照 `018b4ba`（精简前全量，可恢复被删内容）→ `89fafc0`（精简后）
- 关键缺口修复：顶层 CMakeLists 接入 `apply_patches.cmake`（MOSS 引脚补丁 + IDF6 LVGL 热修），此前 object_detect 在 MOSS 板上跑不起来
- object_detect 真机验证通过：OV2640 识别、模型加载 PSRAM、~60ms/帧（15-16fps）、置信度 0.52~0.98；hfr 构建通过未烧录
- 形成独立模块资源基线（Detect CPU1 92%、内部 RAM 余 236KB、PSRAM 堆余 4.95MB）供融合预算

### 2026-09-01　移植需求下达与主体实现
- `requirement.md`：把 esp-who 的检测移植进 xiaozhi，人脸驱动 2-DOF 云台居中，多人按 置信度>远近>居中 择优，完全离线高优先级，object_detect 须作为与 led/motor 平级模块
- 方案定稿：不移植 esp-who 摄像头栈（与 xiaozhi DVP 引脚冲突），只移植模型与逻辑，复用 esp32-camera v2.1.7
- 完成：object_detect 模块、摄像头仲裁（YieldCamera 事件组握手）、多人择优 BetterThan、CPU1 固定任务；分区表扩容 16m-ota5m.csv
- 修复三个根因 bug：RGB 帧 cache 失效（32→64 字节对齐）、检测任务栈溢出（6→16KB）、跟踪路径 NVS 写磨损（限流 10s）
- 解决环境问题：FB-OVF 洪泛（`CONFIG_CAMERA_PSRAM_DMA=y`）、vTaskDelayUntil 连发、MSys/代理坑
- 首次验证：全新烧录过 WiFi `assoc→run` 原崩溃点，60 秒零崩溃、10fps、检出 score 0.97~1.00 并驱动云台

### 2026-09-02　EAPOL 崩溃根治 + 自检/控制台
- 崩溃循环复发（180 秒 26 次，EAPOL 握手堆分配撞坏块）→ 定位真根因：cam_hal 帧缓冲 16 字节对齐，cache 失效整行取整越界覆盖相邻堆块元数据 → 修复为 64 字节对齐（`Frame[0] Offset: 64` 验证生效）
- 新增：开机 45s JPEG 拍照自检 + 60s 倾角三步自检；串口指令控制台 v4（USB-Serial-JTAG，前三版因 UART0 RX 未接线全部失败）
- 垂直轴上仰失效定位到物理层（软件链路排除），留三速度目视测试待定论

### 2026-09-03　串口视频流监视器
帧协议（A5 5A C3 3C + 长度 + JPEG）、VideoStreamTask 三态状态机、日志全局静默/恢复、自动止损、自检守卫；实测 QVGA 16.6fps、80 秒 1330 帧零错误、停流 4 秒恢复检测。同日建立 xiaozhi-server conda 环境（Python 3.10 + torch 2.2.2 CPU + ffmpeg）。

### 2026-09-07　上午　低置信度考察期 + 崩溃案复核
- 检测阈值 55→40，新增低置信度目标考察期逻辑（已实现未实测）
- 用户报频繁重启（旧构建 `5d464b1e6`），addr2line 解码定性堆破坏；审查锁定 InvalidateFrameCache 越界（主）与 VGA 解码缓冲（潜伏）
- 排查过程：清理 4 个占用 COM3 的残留进程 → 基线监听 → sdkconfig 开堆投毒+任务跟踪复现（开机即崩）→ 读 cam_hal.c 证实对齐补丁 9/2 08:46 已落盘、用户崩溃构建为 9/1（早于补丁）→ **结论：根因已被 9/2 补丁修复；投毒版即崩为 HEAP_TASK_TRACKING 双核并发伪影**（其崩溃点在摄像头初始化之前，与帧缓冲无关）
- 收尾：回退调试配置 + VGA 解码缓冲加固（38400→153600B）→ 编译烧录正式版 `b66962a68`

### 2026-09-07　下午　压力测试结案
210 秒压力测试：两轮视频流共 806 帧 0 写错、多组电机运动、人脸检测全程运行——**零 panic 零重启**，结案。日志存 `%TEMP%\com3_stress.log`。

### 2026-09-07　晚　后端启动 + 设备激活 + 文档整合
- 排查"OTA 服务器不可达"：192.168.3.3:8002 无 xiaozhi 服务（那台是公司 OA 机器，RuoYi 对任意路径回 401）；找到本机后端全套并启动（MySQL/Redis/manager-api/xiaozhi-server 五端口监听）
- 设备硬复位验证：OTA 200 → `activating → idle`，无 cloud_off；开机自检（相机 45s + 倾角 60s）完整执行零 panic
- **本文档生成**：整合 Dzc 下全部历史说明文档（8 份源文档 + esp-who 两示例 README + 上游服务端 README 要点），原始文件删除

### 2026-09-07　深夜　start-all.bat 修复 + server-base 重试排查（Claude 会话）
- **现象一：start-all.bat 跑完没有 xiaozhi-server 窗口**。根因：bat 第 4 步 `else (...)` 块内 echo 文本 `(conda 环境 xiaozhi-server)` 的裸 `)` 提前闭合代码块，报 `... was unexpected at this time` 后整个 bat 中断，`start` 永不执行。改成方括号后修复，实测四服务全部拉起（3306/6379/8002/8000/8003 全监听）。详见 §7。
- **现象二：xiaozhi-server 窗口刷 `POST /config/server-base 异步请求失败` 重试日志**。根因：当时 manager-api 已被强杀（日志止于 16:22:51，疑似 stop-all.bat 或关窗），xiaozhi-server 拉不到配置，6 次重试后 ConnectError 退出。配置/secret 经 curl + 手动 app.py 实测均有效，非配置问题。
- 顺带确认：所谓"显示设备状态的 Python 脚本"从不存在——看设备状态用管理后台 `http://127.0.0.1:8002/xiaozhi/`。
- **会话结束状态：所有服务已全部停止（环境干净）**，下次使用直接双击 `start-all.bat` 即可。

### 2026-09-08　人脸跟踪稳定性修复（A 保位 + B1 回路稳定化，Claude 会话）
**现象**：能跟踪，但冗余步骤太多、常过转或到不了位，需多次运动才稳；偶发多次运动也追不上。

**抓串口定性**（`logs/track_capture.log`，MOSS `track:` 诊断日志）：
- **水平轴等幅极限环振荡**：`err` 在 ±13~31px 反复变号，`cmd ±4~10°` 左右反打，位姿 198~218° 间晃，从不进死区（12px）。
- **垂直轴锁死在反方向**：`cmd +7°` 上仰、位姿也走，但 `err_y` 仍 +17~24（脸总在下方）——**物理云台实际没抬上去/保不住**。
- **帧率塌 + 频繁丢检**：跟踪时有效 2~5fps（目标 10），运动中出现大量隔帧 `Faces: 0 (raw best 0.00)`。因检测与步进在**同一任务串行**：`MoveByDegrees` 阻塞期间不采样，走完下一帧又运动模糊漏检。

**根因（两层）**：
1. **纯 P 无阻尼 + `max_delta=10°`（≈15% 视场）单步盲走**：12ms/步下 10°≈57 步≈0.7s 盲走+死区延迟 ⇒ 极限环。
2. **走步结束 `ReleaseSteppersLocked()` 完全断电** ⇒ 无保持力矩，tilt 重力下垂，位姿回读全是"假位置"，回路对着没动的云台一遍遍纠偏。

**修复（分两步，均已编译烧录）**：
- **A 保位**：新增 `MossPoseController::SetHoldOnIdle(hold)`——跟踪期间走步结束保持末相位不断电（`HoldPositionLocked`），手动 jog/move 路径仍释放。`TrackPeople` 一进来即置 true。→ `logical pose` 如实跟随（物理追得上，假位症状消失）。
- **A 步进延时**：跟踪 `delay_ms` 默认 6→12ms（缓步防 28BYJ 失步）。开机扫描仍 4ms。
- **B1 回路稳定化**（`object_detect.cc`，本次新增）：
  - `max_delta_degrees` 10→**4°**（单次 ~0.28s，走楼梯逼近不再 0.7s 盲走）
  - 目标中心 **EMA 平滑**（α=0.5），抑制 bbox 逐帧跳变追偏
  - **连续检出 ≥2 帧才允许移动**（`stable_frames_`），运动模糊/隔帧丢检后的虚假 box 不发指令
  - **移动后锁帧**（`settle_frames_`=2），等云台停稳、曝光恢复再纠偏
- 参数默认值同步改：`object_detect.h` `Params`、板级 MCP `set_params`、`moss_pose_controller.h` `TrackingConfig` 三处 `max_delta=4`、`delay=12`。

**构建环境（踩坑记录，可复用）**：Git Bash 下 `idf.py` 因 `MSYSTEM`/MSys 检测拒绝运行（Git Bash 会给原生子进程重新注入 `MSYSTEM`），且 `idf.py` 不是 PATH 命令（是 `venv python tools\idf.py`）。
→ 用 PowerShell 脚本 `build_a.ps1` / `build_flash.ps1`：设干净 PATH（不继承 mingw 目录）+ 在 PS 内 `Remove-Item Env:MSYSTEM` + 补 `ESP_IDF_VERSION=6.0` `IDF_VERSION=6.0.2`，`powershell -NoProfile -ExecutionPolicy Bypass -File build_flash.ps1` 即编译并烧录 COM3。

**现状**：A 已确证物理动作真实（tilt 假位消失）；B1 已烧录并复测。**B1 复测（`logs/track3_B1.log`，90s）量化**：track 指令 103→**19**（冗余骤减）、pan cmd 全为 ±4°（原 ±5~10 过转）、有效帧率 2~5→**10fps 稳定**（不再因盲走饿死采样）、`err_x` 极限环振幅大幅收敛。若后续仍振荡 → 上 **B2**：把步进移动挪到独立低优先级任务，检测任务持续采样，消除"走步期间不采样"死区。

**回退方法（无 git，靠改源码重编）**：当前固件=B1+保位+delay12。若想退回更早版本，按下面逆改后 `build_flash.ps1` 重烧。**建议每次改动前先另存一份 `build\xiaozhi.bin` 快照**（如 `xiaozhi_b1.bin`），二进制级回退最快；若已覆盖，只能走源码回退。
- **B1 → A（撤控制环，保留下 A 的保位+delay12）**：
  - `object_detect.cc`：删掉 B1 常量（`kStableFramesToMove`/`kSettleFramesAfterMove`/`kCenterEmaAlpha`）；把 `DetectAndTrack` 末尾的"EMA 平滑 + can_move + settle_frames_"一段整体替换回原直调 `person`（用 `best.result->box` 原始四值）→ `pose_controller_.TrackPeople({person}, track_cfg)`；删掉新会话块里的 `ema_cx_=-1`/`stable_frames_=0`。
  - `object_detect.h`：删成员 `stable_frames_`/`settle_frames_`/`ema_cx_`/`ema_cy_`。
  - `max_delta_degrees`：以下三处 4→10 —— `object_detect.h` `Params`、`compact_wifi_board.cc` MCP `set_params`、`moss_pose_controller.h` `TrackingConfig`。
- **A → 原始（再撤保位+delay，回到 6ms/断电）**（一般不必要，仅在保位发热/电池顾虑时）：
  - `moss_pose_controller.cc`：删 `SetHoldOnIdle`/`HoldPositionLocked`/`ReleaseOrHoldLocked`；`MoveByStepDeltasLocked` 结尾改回 `ReleaseSteppersLocked()`；删 `TrackPeople` 开头的 `SetHoldOnIdle(true)`。
  - `moss_pose_controller.h`：删 `SetHoldOnIdle` 声明、`ReleaseOrHoldLocked`/`HoldPositionLocked`、成员 `hold_position_on_idle_`。
  - `delay_ms`：三处 12→6（同上三文件）。

**遗留**：tilt 三速目视测试（`up 10 @15/6/3ms`）仍待做，以区分"失步/堵转 / 机械限位 / 保位"（现保位已加固，若仍垂回说明保持力矩仍不足）。

### 2026-09-08　下午-晚间　显示修复 + 静态电机发热根治 + 跟踪提速/顺滑（Claude 会话）

**OLED 显示——黑屏 + 复位循环（根治）**：
- **现象**：OLED 黑屏 + 垂直电机持续发热 + 约 1s 复位循环（日志 `***ERROR*** A stack overflow in task taskLVGL`）。
- **根因**：`main/display/oled_display.cc` 的 `port_cfg.task_stack` 仅 `6144` 字节，开机跑完 UI/状态栏/电池条即溢出 → taskLVGL 复位循环；每次复位重跑 `Homing` 反复给垂直步进上电 → 电机过热；且在任何帧渲染前已复位 → 黑屏。**= §5-2 检测任务栈溢出的又一实例（taskLVGL 任务）**。
- **修复**：`task_stack = 16 * 1024`。此刻 LVGL 任务高水位 ~9.8KB（健康余量）。

**电池条 / 充电闪电（新增 `compact_wifi_display.h/.cc`，`OledDisplay` 子类覆盖 `SetupBatteryIcon`/`UpdateBatteryIcon`）**：
- 在顶部 `right_icons` flex 组画矩形电池条（18×10 体 + 3×4 极耳），填充宽度随电量比例；充电画闪电。
- **黑底白显色彩坑**：此 OLED SSD1306 无反色，屏文本色为 `lv_color_black()`；自定义控件若写死 `lv_color_white()` 会白对白隐形。必须用 `lv_obj_get_style_text_color(parent, LV_PART_MAIN)` 继承前景色；**传 `LV_PART_MAIN` 而非字面 `0`**（`lv_part_t` 是枚举，传 0 在 `-Werror -fpermissive` 下编译失败）。
- 充电闪电：前景是黑，闪电画在黑填充上会黑对黑隐形 → 用 `lv_obj_get_style_bg_color(lv_screen_active(), LV_PART_MAIN)` 取屏底色作亮色裁出镂空。

**跟踪保位导致的静态电发热（根治）**：
- **现象**：完全静止（无人脸）时垂直电机仍持续发热。
- **根因**：`TrackPeople()` 一进来**无条件** `SetHoldOnIdle(true)`，把 `hold_position_on_idle_` 永久闩死，而整个 `main/` **无任何 `SetHoldOnIdle(false)` 调用**——只要历史跟踪过一次人脸，pan/tilt 线圈就持续通电（尤其倾斜轴保持最大相抗重力下垂）。
- **修复**（`object_detect.cc/.h`）：无人脸期连续 `kNoFaceHoldFrames=30` 帧（约 3s）后调 `pose_controller_.SetHoldOnIdle(false)` 释放线圈；有人脸帧立即重新武装。跟踪期间仍保持（瞄准不下垂）。

**跟踪提速 / 顿挫 / 过冲（P2 连续流式 + 距离自适应）**：
- **现象**：慢且顿挫（"突进→停 150ms→再突进"）；加大 `delay`/步长后更钝、偶发过分移动/漂移。
- **根因**：① 移动走 `MoveByDegrees` 阻塞式整段步进，`can_move` 需 `settle_frames_`+`stable_frames_`（约 150ms）死区 → 节奏"大突进+停顿"= 顿挫；② `StepDelayUs` **只加速无减速**，每段末尾全速硬停 = 咔顿；③ 纯 P 无阻尼 + 高连续移动 + 测量滞后 → 接近中心过冲/漂移。
- **修复（均已编译烧录）**：
  - `StepDelayUs`：加**对称加减速斜坡**（前半加速、后半减速滑停）→ 消除硬停咔顿。
  - `object_detect.cc`：**去掉 settle 死区**，有人脸即每帧流式下发移动（`kStableFramesToMove` 2→1），解除"突进+停顿"节奏。
  - **距离自适应**（用户要求）：目标中心距画面中心 **≥80px → 高速连续接近**；**<80px 进入接近区 → `delay_ms` 翻倍慢速 + `max_delta_degrees` 压到 ≤2° 微调**，抑制过冲/漂移。常量 `kApproachZonePx`。
- **运行时调参（MCP `self.moss.object_detect.set_params`，非持久化，重启回默认）**：当前设备验证档 `delay_ms 6 / fps_limit 13 / max_delta_degrees 16`。注意 6ms 在注释标记的 28BYJ 失步临界；若漂移为失步导致而非过冲 → 把高速档提到 8ms（速度略降但不再丢步）。
- **硬限制**：28BYJ-48 波驱动 + 1/64 减速箱，输出端机械上限约 **29°/秒**。P2 已去掉顿挫/死区实现"满速连续"；再往上唯有半步驱动(8相，STEPS_PER_REV 2048→4096 连锁牵动角度/预置位/NVS/JSON)或换齿轮比更小的电机——都影响其它环节，未做。

**构建/存档提醒**：`IDF_CCACHE_ENABLE=1` 使编译内嵌时间戳/SHA 复用旧对象，**不能靠编译时间或 SHA 判断板是否新固件**——改查特征字符串（如 `CompactWifiDisplay`）。每次改动前建议另存 `build\xiaozhi.bin` 快照，二进制级回退最快（同上方 9/8 B1 回退建议）。

### 2026-09-09　四功能本地化（声纹/音色克隆/知识库/MCP 接入点，Claude 会话）

- **目标**：把智控台四个功能开关「本地化」。遵循「先查现成」：RAGFlow 已内置 `RAGFlowAdapter` + `search_from_ragflow` 插件，只复用其协议、不改源码。
- **MCP 接入点**：本地微服务 `mcp-endpoint-server`（8004），接线完成。
- **声纹识别**：本地微服务 `voiceprint-api`（8005，说话人注册/比对），`config.yaml.voiceprint` 接线完成。
- **知识库**：新建本地微服务 `local-rag-api`（8030，RAGFlow 兼容）。对齐契约：`{"code":0,"data":{...}}` 信封、`/api/v1/*` 端点、Bearer auth，全对照 `RAGFlowAdapter`/`RAGFlowClient`/`search_from_ragflow.py`。**踩坑修复**：召回 JOIN SQL 的 `dataset_id` 未加表前缀 → `sqlite3 ambiguous column name`，三列加 `c.` 前缀解决。端到端测试（health/建库/传文档/文档列表/召回/切片列表）全绿，召回 similarity 0.708。
- **接线**：① config.yaml `search_from_ragflow`→127.0.0.1:8030 + 启用插件；② DB `ai_model_config.RAG_RAGFlow`→8030 + key；③ DB `sys_params.system-web.menu` 四开关置 true（SQL 落 `xiaozhi-deploy\sql\enable_local_features.sql`）；④ 启动脚本加 8030（Python 重生成 CRLF）；⑤ 写 Docker RAGFlow 重方案 `README_RAGFLOW_DOCKER.md`。
- **音色克隆**：保留火山云声音复刻（seed-icl-1.0），功能开关已开，待填火山 appid/access_token（见 §11-9）。
- 注意：本轮仅改配置/DB/脚本，**未改任何固件**；生效需重启 manager-api 与 xiaozhi-server。

**现场复验（下午，用户要求「你自己先跑一遍」，实机在线验证）**：
- 8 服务全监听：3306 MySQL / 6379 Redis / 8000+8003 xiaozhi-server / 8002 manager-api / 8004 MCP / 8005 声纹 / 8030 知识库。设备 COM3 人脸跟踪固件稳定（~150s 无崩溃，`faces 1`）。
- **DB 四项开关核实**：`system-web.menu` 四个 `features.*.enabled` 全 `true`；`ai_model_config.RAG_RAGFlow` = `http://127.0.0.1:8030` + key；`server.mcp_endpoint` = `…/mcp_endpoint/health?key=<YOUR_MCP_ENDPOINT_KEY>`（32 位完整）；`server.voice_print` = `…:8005/voiceprint/health?key=<YOUR_VOICEPRINT_KEY>`；`voiceprint_similarity_threshold=0.4`——即 MCP/声纹两个接入点 URL 本就已接线到本地 8004/8005。
- **三微服务健康**：8030 `code:0 healthy`；8005 `status:healthy,total_voiceprints:0`；8004 带 key 健康检查 `result.status=success`（key 为 `data/.mcp-endpoint-server.cfg` 首次启动自动生成，非根目录模板 cfg）。
- **知识库端到端复验（对照 `RAGFlowAdapter` 原始请求形状）**：health→list(data 为 list)→create(avatar data-uri + permission=me + chunk_method=naive)→upload(multipart)→parse(chunks)→listChunks→retrieval(召回 1 片)→delete，全部 `code:0`，字段/信封与 Java 适配器逐一对上。测试脚本 `tmp/test_ragflow_live.py`，跑完已删测试库。
- **缓存结论（关键）**：manager-api 读配置走 `getValue(code,true)`（Redis `sys:params` hash）与 `getModelByIdFromCache`（Redis `model:data:*`）。实测 Redis 现仅缓存 `{server.secret/server.websocket/server.auth.enabled/server.mqtt_gateway}` 与 `{VAD_SileroVAD/ASR_FunASR}`；`system-web.menu`/`server.mcp_endpoint`/`server.voice_print`/`RAG_RAGFlow` **均不在缓存** → 下一次请求即从 DB 现读现用，**无需重启 manager-api 即生效**。xiaozhi-server 已在 14:31/14:43 重启（晚于 config.yaml 14:19 改动），config 已加载。

### 2026-09-09　晚间　四服务掉线与恢复（Claude 会话）

- **起因（教训）**：上一阶段会话把 manager-api 当**后台任务**（`run_in_background`）拉起，而非 start-all.bat 的 `start` 分离窗口；会话/任务被清理时随之中断 → 8002/8000/8003（+8005 一度未就绪）掉线。**今后长驻服务一律走 start/stop-all.bat 或 `start` 分离，勿挂后台任务。**
- **恢复（逐个 detach 拉起）**：manager-api(`java -jar`,~30s)、voiceprint-api（模型加载完即自动监听）、xiaozhi-server。现 8 端口全监听、各唯一实例：3306 MySQL/6379 Redis/8002 manager-api(13984)/8000+8003 xiaozhi-server(2368)/8004 MCP/8005 声纹/8030 知识库；智控台 8002 与 websocket 8000 均 HTTP 200，三微服务健康。
- **xiaozhi-server 启动坑（新）**：起它必须**逐字匹配 start-all.bat 的行**——`cmd /k "chcp 65001 >nul && call C:\Users\123\miniconda3\Scripts\activate.bat xiaozhi-server && cd /d ... && python app.py"`；**不要在前面加 `set PYTHONIOENCODING=/set PYTHONUTF8=` 前缀**（会干扰 conda `activate.bat`，导致 opuslib_next 找不到 Opus 库 `Could not find Opus library` 而崩溃）。且需**先保证 manager-api 已就绪**再起 xiaozhi-server（否则 config 拉取重试超 6 次即退出）。顺带：直接用 env 的 `python.exe app.py`（不 activate）同样会因 opus 库不在 PATH 而崩，必须走 activate。
- 临时恢复脚本留在 `tmp\restart_down.bat`/`start_xz2.bat`（一次性，勿依赖）；正式启停仍用 `start-all.bat`/`stop-all.bat`。

### 2026-09-09　删除 USB 有线视频流（Claude 会话）

**需求**：摄像头数据改为无线回传给服务器，直线路径完全删除、只留无线。

**范围确认**（用户拍板）：① 现在就删有线（接受短暂无视频输出，无线方案后续全新实现）；② 保留"边看边跟踪"能力供无线复用。

**删除内容**（`main/boards/bread-compact-wifi/compact_wifi_board.cc`，编译验证通过，`xiaozhi.bin` 生成）：
- `kVideoMagic`/`kVideoChunkBytes` 帧协议常量；`WriteVideoAll`（USB-Serial-JTAG 分块写）、`VideoStreamTask`（含边看边跟踪宿主）、`video_state_/video_fps_/video_task_` 三态、`VideoState` 枚举
- 串口控制台 `video 1 [fps]/0` 指令分支及其帮助提示
- `StartSerialConsole` 里 VideoStreamTask 创建（USB-Serial-JTAG 分支）
- 相机自检的 `video_state_ != kIdle` 守卫（无流冲突，自检现总是执行）

**保留供无线复用**：`ObjectDetect::DetectOnJpegFrame`（边看边跟踪核心，改为休眠态，原重复调用点已删）、`SetFrameSize`/`CaptureJpeg`/摄像头仲裁原语。`scripts/video_monitor.py` 随之弃用。

**决策备忘**：无线方案尚未实现，此刻板上无视频回传通道；`DetectOnJpegFrame` 能力静待无线推流任务重建时接入。

### 2026-09-09　无线视频回传实现（方案 1：串口触发 + 浏览器看画面，Claude 会话）

**需求**：把摄像头数据无线回传服务器。拍板方案 1 —— 设备串口 `stream` 指令触发，无服务端主动拉流。

**设备固件**（`compact_wifi_board.cc`，编译验证通过，`xiaozhi.bin` 生成）：
- 重加 `VideoState` 三态 + `WirelessVideoStreamTask`（CPU1 16KB，`xTaskCreatePinnedToCore`）：`CaptureJpeg`(QVGA) → `WS Send(binary)` → 按 fps 配速。
- 复用既有 `CreateWebSocket(2)`（`managed_components/78__esp-ml307`），host 从语音 `Settings("websocket").url` 解析同主机、端口换 8080（`kMossVideoRelayPort`）+ `ExtractWsHost`。
- ⚠️WS `Send` 单帧限 65535B → 推流固定 QVGA，帧 `>65000` 丢弃。SS `stream 1 [fps]/0`（fps clamp 1–15 默认 8）。
- **边看边跟踪**：流期间检测任务让位(paused)，流任务按 fps_limit 节流调 `DetectOnJpegFrame`——此前休眠的能力正式接入。

**服务端** `xiaozhi-local-services/video-relay/`（新建）：
- `main.py`（aiohttp，一个依赖）：WS `/stream` 收 binary 帧 → `latest_jpeg` 缓存 + `_broadcast`；`/video`(multipart/x-mixed-replace MJPEG)、`/`(HTML `<img>`)、`/health`。
- conda env `video-relay`（python3.10 + aiohttp 3.14）；`start-all.bat` 加第 8 块 + 摘要行，`stop-all.bat` 端口表加 8080。
- **端到端已测**：relay 起在 8080 → `/health` 200、`/` 200 HTML；模拟 WS 设备发帧 → `/video` 正确出 MJPEG boundary + 帧体，health `device_connected:true`。

**待烧录实测**（未自动烧录，避免覆盖稳定固件）：烧录 → `stream 1 8` → 浏览器 `http://192.168.3.240:8080/` 出图 + 云台跟随 → `stream 0` 停流检测恢复。

---

## 11. 遗留事项

1. **垂直轴上仰失效**（9/8 保位加固后待三速复测）：软件全链路已排除；9/8 已加跟踪保位（走步不断电抗重力下垂），`logical pose` 已确证如实跟随。三速目视：`up 10 @15ms → @6ms → @3ms`——抬得起但垂回→保位仍不够；快速不抬→失步/堵转需再查机械或线序。
2. **低置信度考察期**（9/7 实现）未实测：预期假目标"跟踪居中 5s→丢弃→3s 抑制→再捕获"循环，云台周期性小幅动作属正常。
3. **语音对话端到端**：激活已通，唤醒后 ASR/LLM/TTS 全链路待用户实测。
4. **`taskLVGL` 栈**（9/8 已根治）：`port_cfg.task_stack` 6144→16KB，当前高水位 ~9.8KB（健康余量）。历史"最低 552B"是在旧 6144 栈下的警示，已随 16KB 修复解除；显示相关改动仍留意栈。检测任务也同为 16KB。
5. **跟踪极限环振荡**（9/8 B1 修复，复测通过）：根因=纯 P 无阻尼 + `max_delta=10°` 单步盲走 + 检测/步进串行 + 走步断电假位。B1 复测：track 103→19、pan ±4°、fps 2~5→10。**9/8 晚 P2 又去掉了 B1 的 settle 锁帧死区**（改流式 + 距离自适应），进一步提速顺滑；若走步期间还需"不饿死采样"，仍可上 **B2：把步进挪到独立任务**。
6. 电池 ADC 未做真机标定（当前按分压假设的原始读数）。
7. **9/8 晚改动待实测确认**：① 静态无人脸电机发热是否已消除（无人脸 3s 后释放线圈）；② P2 连续流式 + 距离自适应后，提速/顿挫/过冲是否达到预期；③ 运行档 `delay 6/ fps 13/ max_delta_degrees 16` 为 MCP 运行时参数**非持久化**，确认满意后需固化为默认值（`object_detect.h Params` / 板级 `set_params` / `moss_pose_controller.h TrackingConfig` 三处），否则重启回默认。若出现漂移，先判断是 6ms 失步（→ 提到 8ms）还是过冲（→ 收紧 `kApproachZonePx`）。
8. **四功能接线生效**（9/9 下午已现场复验通过）：config.yaml(`search_from_ragflow`) 与 DB(`ai_model_config.RAG_RAGFlow`/`sys_params`) 已改。xiaozhi-server 已在 14:31/14:43 重启加载新 config；manager-api 经缓存分析**无需重启**（`system-web.menu`/`server.mcp_endpoint`/`server.voice_print`/`RAG_RAGFlow` 均未进 Redis 缓存，走现读 DB）。三个 Python 微服务（8004/8005/8030）已纳入 start/stop 脚本且全部健康。若日后遇诡异旧配置，`stop-all.bat → start-all.bat` 重启仍是最稳兜底。
9. **音色克隆（火山云）待填凭证**：智控台 → 模型配置 → 声音复刻模型 `TTS_HuoshanDoubleStreamTTS`(type=`huoshan_double_stream`) 填火山 `appid`+`access_token`（声音复刻需开通 `seed-icl-1.0`），再在智控台「音色克隆」上传音频训练。本地克隆方案按用户要求**未做**。
10. **知识库 dataset_id 待填**：首次在智控台建知识库后，把得到的 dataset_id 填进 `config.yaml → plugins.search_from_ragflow.dataset_ids`（留空则 search_from_ragflow 插件检索全库）。
11. **无线视频回传（9/9 实现，待烧录实测）**：方案 1 已完成——设备 `stream 1/0` 串口触发，WS 推 QVGA JPEG 到 `video-relay:8080`，浏览器 `http://192.168.3.240:8080/` MJPEG 实况，边看边跟踪已接入（§4.4/§10 09-09）。固件**已编译未烧录**，服务端端到端已自测。待：烧录真机 → `stream 1 8` → 浏览器看画面 + 云台跟随 → `stream 0` 验证停流恢复。后续可选增强：MCP 工具触发（方案 2）、服务端主动拉流（方案 3）。

---

## 12. 源文档合并记录（以新盖旧，原文件已删除）

| 源文档 | 日期 | 并入去向 | 原文件 |
|---|---|---|---|
| `Headware_Information\pin_map.md` | 08-21 | §3.1 引脚总表 | 已删除 |
| `Headware_Information\interfaces_and_nodes.md` | 08-21 | §3.2 外设接口 | 已删除 |
| `Headware_Information\power_and_constraints.md` | 08-21 | §3.3 电源要点 | 已删除 |
| `esp-who-master\README.md` | 08-31 | §9 | 已删除 |
| `esp-who-master\PROGRESS.md` | 08-31 | §9（裁剪/git 细节压缩）+ §10 | 已删除 |
| `esp-who-master\HANDOVER.md` | 08-31 | §3/§5/§9；"融合注意事项"已被移植结果覆盖 | 已删除 |
| `esp-who-master\examples\object_detect\README.md` | 08-31 | §9 示例用法 | 已删除 |
| `esp-who-master\examples\human_face_recognition\README.md` | 08-31 | §9 示例用法（BOOT 键交互） | 已删除 |
| `requirement.md` | 09-01 | §4.1（需求已全部实现） | 已删除 |
| `xiaozhi-server\.zcode\plans\plan-*.md` | 09-02 | §7（conda 环境计划已执行完成） | 已删除 |
| `xiaozhi\PROGRESS.md` | 09-07 | §4/§5/§6/§8/§11 + §10 历史记录 | 已删除 |
| `xiaozhi\CRASH_DEBUG_PROGRESS.md` | 09-07（最晚） | §1/§5/§6/§7/§11 + §10 历史记录 | 已删除 |
| `xiaozhi-deploy\upstream-repo\README.md`（上游官方） | 07-23 | §7.1 上游服务端要点 | 已删除（完整部署文档仍在 `upstream-repo\docs\`） |
| `xiaozhi-deploy\PROGRESS.md` | 09-09 | §7.2 + §10 历史记录（四功能本地化进度） | 已删除 |

未合并、不删除的说明类文件（属代码树/上游发布物，非本项目交接文档）：xiaozhi 固件仓库内各板卡/脚本 README、`xiaozhi\.github\SUPPORT.md`、`xiaozhi-deploy\redis\README.txt` 等。

### 12.1 冲突裁决记录（以新盖旧）
- OTA 服务器：旧"192.168.3.3:8002 未运行属既有状况" → 新结论"后端在本机 240:8002，已启动、激活通过"（§7）
- 检测任务资源：旧 esp-who 独立版"优先级 2/栈 4KB/CPU1 92%" → 新 xiaozhi 集成版"优先级 3/栈 16KB/CPU ~20-43%"
- 192.168.3.3 整台机器与本项目无关（公司 OA）

---
*接手须知：先读 §1 总状态与 §11 遗留事项；硬件红线见 §3.1（GPIO3）；崩溃复发判断见 §5-4；每做一步请在 §10 历史记录追加一行、改动仓库在 §8 登记。*
