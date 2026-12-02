# 0.5.1：新人物卡无需 PMX2KK DLL

**本版最主要的升级：新导出的人物卡不再需要安装 `PMX2KK.SourceHeadBridge.dll`。** 在 Blender 点击“导出 KK 人物”，最终只需把配套的 **PNG 人物卡 + zipmod** 放入游戏。

身体适配、衣发物理配置、碰撞校准和随表情变化的颈部接缝，在导出时自动烘焙成原生资源及标准卡数据。玩家端不再由我们的自有 DLL 逐帧接管模型。Blender 的操作方式不变，不需要先导出回 PMX。

## 升级方法

1. 在 Blender 4.5 LTS 安装并启用 `PMX2KK-Blender-0.5.1.zip`。已有可用的 0.4.10 转换环境可以继续使用；新用户点击“首次配置”，选择原版 KK 目录。
2. **重新导出角色**，同时使用同一次生成的 PNG 与 zipmod。只升级 Blender 插件不会改变旧卡。
3. PNG 放入 `KK/UserData/chara/female`，zipmod 放入 `KK/mods`。

“无需 DLL”指无需 **PMX2KK 自有运行库**。ABMX、UncensorSelector、ModBoneImplantor、OverlayMods 等标准社区插件仍需安装；缺少时可使用本次公共依赖包，或点击插件中的“打开 KK 公共依赖”。已有组件不要重复安装或盲目降级。

如果只使用 0.5.1 重新导出的角色，可以在退出游戏后停用旧 `PMX2KK.SourceHeadBridge.dll`；仍需使用旧卡时请保留它。新旧资源使用独立命名，插件不会自动删除玩家文件。

## 自动化与验证

- 每次根据当前 Blender 场景测量骨架、物理和接缝，不使用开发者角色快照或按角色名称设置修正。
- 在私有游戏副本中串行采集，完成、失败或取消后回收自己的后台进程。
- 交付前，在没有自有运行库的游戏中检查资源载入、骨骼绑定、115 个表情通道的坐标、颈部接缝及碰撞配置。
- 已完成甘雨完整导出、利维坦空环境配置与完整导出、小刻原生烘焙校验；最终安装包通过安装、启用、禁用和旧依赖目录升级检查。详见[验证记录](https://github.com/ZhiyeLi/pmx2kk/blob/v0.5.1/docs/VALIDATION-v0.5.1.md)。

## 附件

- `PMX2KK-Blender-0.5.1.zip`：Blender 插件安装包。
- `PMX2KK-KK-Dependencies-0.5.1.zip`：标准社区插件依赖包；不含 PMX2KK 自有 DLL，仅适用于原版 KK。
- `PMX2KK-Dependency-Sources-0.5.1.zip`：第三方对应源码及许可，普通使用无需安装。
- `SHA256SUMS.txt`：附件校验值。

本版不再提供独立的 PMX2KK Runtime 安装包。GitHub 自动生成的 Source code ZIP 是源码，不是 Blender 插件安装包。

## 支持范围

支持 Windows x64、Blender 4.5 LTS、原版 KK 女性角色；不支持 KKS。首次导入 PMX 需要 MMD Tools。首次配置自动取得 SB3Utility，需要联网；无需独立安装 Python、Unity Editor 或 Visual Studio。制作阶段内部使用的拟合与采集 DLL 不进入玩家交付包。

碰撞及衣发摆动采用原生 DynamicBone 近似；旧 DLL 的额外碰撞迭代和运行中改肤色后的实时重新调色未迁移。大幅姿势仍可能穿插或拉扯，自动校验不能替代逐角色外观验收，也不代表已覆盖所有整合包版本。

游戏资源、校准数据、源模型、贴图与测试人物卡不随 Release 分发。完整步骤见[安装与升级](https://github.com/ZhiyeLi/pmx2kk/blob/v0.5.1/docs/SETUP-v0.5.1.md)。
