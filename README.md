# pmx2KK

**Blender 插件 0.4.7 · KK 运行库 0.3.16 · Windows / Blender 4.5 LTS / 原版 Koikatsu**

将 PMX 导入 Blender，编辑当前角色后，直接导出配套的 `.zipmod` 与 `.png` 人物卡。无需先把修改后的场景导出回 PMX。新版保留源头模，适配 KK 身体与表情，并提供近似的衣发、饰品物理。

首次使用只需自行安装 Blender、MMD Tools 和原版 KK；在插件中选择 KK 目录，自动生成本机转换环境。额外开放依赖随包提供，SB3Utility 从上游 GitHub 自动下载并校验。首次需要联网，**不需要开发者的私有校准数据或手工制作环境 JSON**。见[从空环境安装](docs/SETUP-v0.4.7.md)。

## 下载与升级

- [v0.4.7 Release](https://github.com/ZhiyeLi/pmx2kk/releases/tag/v0.4.7)
- `PMX2KK-Blender-0.4.7.zip`：在 Blender 中安装的通用插件。
- `PMX2KK-KK-Dependencies-0.4.7.zip`：游戏运行库 0.3.16 与所需开放依赖；退出游戏后将内容复制到 KK 根目录。
- `PMX2KK-Dependency-Sources-0.4.7.zip`：第三方对应源码及许可，普通用户无需安装。
- `SHA256SUMS.txt`：下载文件校验值。GitHub 自动生成的 Source code ZIP 是源码，不能作为 Blender 插件安装。

从 0.4.6 升级只需替换 Blender 插件并重新运行首次配置，KK 运行库仍为 0.3.16，已有配套 PNG/zipmod 无需重新导出。旧版 0.2.1 的原生头部路线和资源不因此变成新版保形头模；要改用新版，应重新转换。

## 使用流程

1. 安装并启用插件；首次导入 PMX 另需 MMD Tools。
2. 点击“首次配置”，选择自己的 KK 目录，等待自动准备完成。
3. 在 3D 视图右侧 **KK** 面板导入 PMX，或选择已经导入的角色骨架。
4. 编辑网格、权重、UV、贴图和形态键后，点击 **导出 KK 人物**。
5. 将 `.zipmod` 放入 `KK/mods`，配套 `.png` 放入 `KK/UserData/chara/female`，并安装运行库。

详细操作与支持限制见 [Blender 使用说明](blender/README.txt)、[本次更新](docs/RELEASE-v0.4.7.md)、[验证范围](docs/VALIDATION-v0.4.7.md)。

## 本次修复

0.4.7 统一后台进程托管，修复校准测试遗留进程导致的启动冲突。KK / Studio 每阶段完成后必须确认退出；退出超时、异常、取消、禁用插件或 Blender 异常关闭均回收本次进程树。重试只回收有匹配私有路径、PID 与创建时间记录的校准进程，不要求玩家手工清理后台，也不强行多开游戏。转换和物理算法保持不变。

物理采用 KK DynamicBone 近似，不能等价复现 PMX 六轴关节或布料自碰撞。大幅姿势下仍可能发生衣料拉扯、穿插和局部发束被碰撞顶起。本版没有自动减面，也不承诺任意角色无需人工检查。

## 源码结构

| 路径 | 内容 |
|---|---|
| `blender/pmx2kk_export/` | 0.4.7 场景导出前端 |
| `blender/pmx2kk_export/engine/` | 随插件冻结的转换内核 0.3.16 |
| `blender/pmx2kk_export/engine/runtime/` | KK 运行库 C# 源码及构建入口 |
| `blender/tests/`、`blender/tools/` | 自动测试、诊断探针、发布构建脚本 |
| `pmx2kk/`、原有 `tests/`、`tools/` | 保留的 0.2.1 转换器；未用新版内核覆盖 |

[开发与构建](docs/DEVELOPMENT-v0.4.7.md) · [前端/内核边界](blender/docs/CORE-BOUNDARY.txt) · [0.2.1 历史版本说明](https://github.com/ZhiyeLi/pmx2kk/tree/v0.2.1)

## 许可与素材

自主代码和文档沿用 [pmx2KK Noncommercial Source License](LICENSE)：允许非商业使用、修改及按相同条款分享，商业使用需另获书面许可。这是源码可见的非商业项目，不宣称为 OSI 开源软件。第三方依赖使用各自许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

不随源码或本次 Release 分发游戏资源、校准资产、原模型、贴图、人物卡或 zipmod。转换后的资产仍受源素材作者规约约束。旧版展示图与署名仍见 [原有示例](examples/README.md)。

## 作者的话

本项目完全由GPT 6 Astra构建，由人工在生成中进行人工纠偏与事实性对齐。——我Vibe Coding。

实现功能的自动化总是让人兴奋的，不是吗？虽然KK已经是旧时代的遗老了，我们仍然希望它能够在新时代下得到焕新。VRChat看上去已经接过开源社区的接力棒了，虽然pmx模型此时此刻依然占据着主生态位。未来是谁的天下呢？我们拭目以待。
