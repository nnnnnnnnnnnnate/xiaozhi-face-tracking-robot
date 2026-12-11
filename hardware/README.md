# MOSS 硬件 — 原理图与 PCB

MOSS 人脸跟踪云台门控与电机驱动板 的硬件设计工程(Altium Designer)。

## 目录结构
```
hardware/
├─ PCB.pcbdoc                          # 主控板 PCB 工程
└─ Schematic1/
   ├─ P1_供电部分.schdoc                # 电源/供电部分原理图
   └─ P2_主控及外设.schdoc              # 主控与外围设备部分原理图
```

## 说明
- 当前仓库仅包含主控板的原理图与 PCB 工程;
- 视觉模块(MOSSFIT)、电机驱动、车灯复用模块等配套示意图见 `deploy/handover.md`;
- 文件均为 Altium 格式,单个文件远小于 Gitee 50MB 上限,可直接入库;
- 打样/生产用请以 EDA 工具打开工程并导出 Gerber/博尔。

## 配套
固件构建脚本见 `deploy/build_*.ps1`；本地服务见 `services/`。
![输入图片说明](%E5%B0%81%E9%9D%A2%E5%9B%BE.png)