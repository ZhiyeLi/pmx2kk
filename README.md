# pmx2KK

**Blender 插件 0.4.5 · KK 运行库 0.3.15 · Windows / Blender 4.5 LTS / 原版 Koikatsu**

将 PMX 导入 Blender，编辑当前角色后，直接导出配套的 `.zipmod` 与 `.png` 人物卡。无需先把修改后的场景导出回 PMX。新版保留源头模，适配 KK 身体与表情，并提供近似的衣发、饰品物理。

本版需要本地 KK 转换环境与校准数据，以及配套的游戏运行库。**通用安装包不包含游戏资产或校准数据，也没有一键生成完整校准环境的向导。** 尚未准备环境的用户请先阅读[环境说明](docs/SETUP-v0.4.5.md)，不要将其理解为下载即用的独立转换程序。

## 下载与升级

- [v0.4.5 Release](https://github.com/ZhiyeLi/pmx2kk/releases/tag/v0.4.5)
- `PMX2KK-Blender-0.4.5.zip`：在 Blender 中安装的通用插件。
- `PMX2KK-Runtime-0.3.15.zip`：游戏运行库与安装说明。DLL 放入 `KK/BepInEx/plugins`，仅保留一份，然后重启游戏。
- `SHA256SUMS.txt`：下载文件校验值。GitHub 自动生成的 Source code ZIP 是源码，不能作为 Blender 插件安装。

从近期 0.3.x 运行库升级到 0.3.15，已有配套 PNG/zipmod 无需重新导出即可使用本次物理修复。旧版 0.2.1 的原生头部路线和资源不因此变成新版保形头模；要改用新版，应重新转换。

## 使用流程

1. 安装并启用插件；首次导入 PMX 另需 MMD Tools。
2. 在插件设置中“载入转换环境”，选择自己准备的环境 JSON。
3. 在 3D 视图右侧 **KK** 面板导入 PMX，或选择已经导入的角色骨架。
4. 编辑网格、权重、UV、贴图和形态键后，点击 **导出 KK 人物**。
5. 将 `.zipmod` 放入 `KK/mods`，配套 `.png` 放入 `KK/UserData/chara/female`，并安装运行库。

详细操作与支持限制见 [Blender 使用说明](blender/README.txt)、[本次更新](docs/RELEASE-v0.4.5.md)、[验证范围](docs/VALIDATION-v0.4.5.md)。

## 本次修复

撤回导致头部、手臂附近衣物脱离跟随的布面保形与显示代理骨。保留原生身体蒙皮跟随，修正次级物理的参考系、阻尼及惯性驱动，降低耳部和头发的低频卷曲与高频抖动；耳部继续模拟。碰撞候选筛选和性能优化保留。

物理采用 KK DynamicBone 近似，不能等价复现 PMX 六轴关节或布料自碰撞。大幅姿势下仍可能发生衣料拉扯、穿插和局部发束被碰撞顶起。本版没有自动减面，也不承诺任意角色无需人工检查。

## 源码结构

| 路径 | 内容 |
|---|---|
| `blender/pmx2kk_export/` | 0.4.5 场景导出前端 |
| `blender/pmx2kk_export/engine/` | 随插件冻结的转换内核 0.3.15 |
| `blender/pmx2kk_export/engine/runtime/` | KK 运行库 C# 源码及构建入口 |
| `blender/tests/`、`blender/tools/` | 自动测试、诊断探针、发布构建脚本 |
| `pmx2kk/`、原有 `tests/`、`tools/` | 保留的 0.2.1 转换器；未用新版内核覆盖 |

[开发与构建](docs/DEVELOPMENT-v0.4.5.md) · [前端/内核边界](blender/docs/CORE-BOUNDARY.txt) · [0.2.1 历史版本说明](https://github.com/ZhiyeLi/pmx2kk/tree/v0.2.1)

## 许可与素材

自主代码和文档沿用 [pmx2KK Noncommercial Source License](LICENSE)：允许非商业使用、修改及按相同条款分享，商业使用需另获书面许可。这是源码可见的非商业项目，不宣称为 OSI 开源软件。第三方依赖使用各自许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

不随源码或本次 Release 分发游戏资源、校准资产、原模型、贴图、人物卡或 zipmod。转换后的资产仍受源素材作者规约约束。旧版展示图与署名仍见 [原有示例](examples/README.md)。

## 作者的话

本项目完全由GPT 6 Astra构建，由人工在生成中进行人工纠偏与事实性对齐。——我Vibe Coding。

实现功能的自动化总是让人兴奋的，不是吗？虽然KK已经是旧时代的遗老了，我们仍然希望它能够在新时代下得到焕新。VRChat看上去已经接过开源社区的接力棒了，虽然pmx模型此时此刻依然占据着主生态位。未来是谁的天下呢？我们拭目以待。
