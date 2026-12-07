# 0.5.5 — 2026-12-07

优化环境配置，允许反复重配置与最多三次下载重试；修复半透明衣物的 Alpha 和深度遮挡，以及适配 KK 身体胸部纹理。采用已验收的 0.5.4.10 实现，无需玩家端 PMX2KK DLL。见 [发布说明](docs/RELEASE-v0.5.5.md) 与 [安装说明](docs/SETUP-v0.5.5.md)。

# 0.5.4 — 2026-12-07

修复模型与导出流程兼容性，完成可选原生 KK 身体适配、身体肤色对齐及头颈连接优化。默认同时输出原始模型卡和归一化 KK 身体卡；不增加自有游戏 DLL。安装、双卡使用方法和验证范围见 [发布说明](docs/RELEASE-v0.5.4.md) 与 [安装说明](docs/SETUP-v0.5.4.md)。

# 0.5.1 — 2026-12-02

Blender 导出集成原生资源烘焙：交付 PNG + zipmod，不再要求自有游戏 DLL。每次从当前模型测量骨架补偿、接缝及碰撞，交付前在隔离游戏中自动加载校验。标准社区插件仍为依赖。见 [安装说明](docs/SETUP-v0.5.1.md)、[开发与验证](docs/DEVELOPMENT-v0.5.1.md) 和 [完整日志](blender/CHANGELOG.txt)。

# 0.4.5 / KK runtime 0.3.15 — 2026-11-30

发布 Blender 场景导出器，修复衣发跟随与低频摆振。详见 [发布说明](docs/RELEASE-v0.4.5.md) 和 [完整插件日志](blender/CHANGELOG.txt)。旧版源码保留在原目录。

# Changelog

## 0.2.1

- Fix eye/mouth skin rings through source UV projection and continuous hole filling.
- Bound and smooth native face fitting, share coincident seam displacement, and update normals.
- Import skin through uncompressed DDS mip chains; verify Unity ARGB32 format and payload.
- Preserve native face topology, UVs, 81 expression channels, accepted body fit and iris colors.
- Publish Chinese setup/user/developer guides, noncommercial source terms and three asset-free presets.

## 0.2.0 (local development)

- Normalize head/hair/accessories using eye/chin landmarks rather than accessory bounds.
- Fit body width from shoulders and transfer source skin/iris appearance to native KK parts.
- Store colored irises in KSOX card data and use canonical body/face sliders.

## 0.1 (local development)

- Establish the Blender inspection, native body/hair/head conversion and zipmod/card packaging workflow.
