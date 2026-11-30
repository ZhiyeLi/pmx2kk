# 0.4.5 环境与安装

## 已验证环境

Windows、Blender 4.5 LTS、原版 Koikatsu（Unity 5.6.2，女性角色）。不支持 Sunshine，也未验证男性角色。插件使用当前 Blender 自身启动后台工作进程；不要求第二份 Blender，也不是无 Blender 的独立 GUI。

导入 PMX 需要已启用的 MMD Tools。导出当前 `.blend` 不会重新读取 PMX。
KK 需要 BepInEx、Sideloader、ExtendedSave、KKAPI、KKABMX、LitJSON 等与校准环境一致的依赖。
资源构建需要 SB3Utility；C# 运行库由 Windows .NET Framework 编译器构建，引用用户本地 KK 和插件程序集。
这些外部依赖不随包分发。

## 必需的本地转换环境

参考 `blender/environment.example.json`，填写以下五项，在插件偏好设置中点击“载入转换环境”：

| 字段 | 含义 |
|---|---|
| `game` | 自己的原版 KK 安装目录 |
| `sb3` | 含 `plugins/UnityPlugin.dll` 的 SB3Utility 目录 |
| `shader_template` | 从自己游戏环境准备的 Studio 材质模板 |
| `base_card` | 自己准备的原版 KK 基础女性卡 |
| `fit_environment` | 本地目标游戏校准 `environment.json` |

示例 JSON 中都是占位路径，不能直接运行。目标游戏校准描述原生身体/面部响应、基准骨架、绑定矩阵及相关资产；不是一个源角色的静态比例 preset。必须匹配当前 KK 安装及依赖哈希，完整保留它引用的本地文件。插件每次转换会重新测量当前源场景。

本次发布没有独立的一键校准采集向导；这些目标环境数据也没有随公开包提供。已有校准环境的用户可以直接导入；尚无环境的用户需要先准备匹配的校准数据。不要用空 JSON、其他人物的参数或删除哈希验证来绕过检查。旧版 0.2.1 的五项路径和素材模板教程不能代替新版身体响应校准。

## 安装与更新

Blender → 编辑 → 偏好设置 → 插件 → 从磁盘安装 `PMX2KK-Blender-0.4.5.zip` 并启用。导出器不会自动向 KK 安装文件。

退出 KK 与 CharaStudio，备份原运行库，把运行库包中的 `PMX2KK.SourceHeadBridge.dll` 放到 `KK/BepInEx/plugins`。在子目录也检查是否有旧版副本，仅保留一份。重启游戏。

已有近期版本生成的卡可以只更新运行库；这次修复不需要重新生成 PNG/zipmod。更换人物资源时应始终使用同次导出的配套文件。

## 首次检查

在 Blender 中预检材质分类、骨骼、表情和物理语义。输出后在游戏中检查静止、转头、抬臂、步行、大幅姿势、眨眼与嘴型。极端姿势的裙摆拉扯及局部碰撞形变属于当前已知限制。
