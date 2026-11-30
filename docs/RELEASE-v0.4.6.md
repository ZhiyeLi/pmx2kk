# Blender 0.4.6：从自己的 KK 自动建立转换环境

修复 0.4.5 在全新安装后缺少 SB3Utility、材质模板、基础卡和校准数据而无法导出的问题。

- 在 KK 面板选择一次游戏目录，后台完成依赖准备、基础卡生成、身体/头骨/嘴型采样、材质模板生成及运行库构建。
- 开放依赖随安装包提供；SB3Utility 21.0.3 从上游 GitHub 自动下载并校验。无需 Unity Editor、Visual Studio、独立 Python 或作者的私有环境。
- 用本机游戏生成校准数据；Maker 仅生成基础卡，身体响应在 Studio T 姿态下采样，避免预览动作污染测量。
- 兼容公开版 SB3 的 FBX 与形态键接口；子阶段失败会终止导出并报告日志。
- 固定兼容的 ABMX 5.2.3；避免 5.4 内部接口变更导致初始化中断。
- 显式初始化新建 DynamicBone 的排除列表和不旋转列表，修复原版游戏环境中的空引用；不再依赖其他插件替原生组件补默认值。
- 为整套源发型生成独立的空后发条目，避免新基础卡叠加原生头发；不需要社区“无后发”mod。
- 游戏运行库更新至 0.3.16；本轮不改变物理或蒙皮算法。

下载 `PMX2KK-Blender-0.4.6.zip` 安装到 Blender，点击“首次配置”。配置完成后将生成的 `KK-Runtime` 内容复制到 KK；同样的依赖也单独提供为 `PMX2KK-KK-Dependencies-0.4.6.zip`。`PMX2KK-Dependency-Sources-0.4.6.zip` 供第三方源码及许可查阅，普通用户无需安装。

首次配置需要连接 GitHub。只支持 Windows / Blender 4.5 LTS / 原版 KK（含 CharaStudio），不支持 Sunshine。游戏资源、角色素材和本机校准数据不随发布分发。

[完整安装说明](https://github.com/ZhiyeLi/pmx2kk/blob/v0.4.6/docs/SETUP-v0.4.6.md) · [验证范围](https://github.com/ZhiyeLi/pmx2kk/blob/v0.4.6/docs/VALIDATION-v0.4.6.md)
