# 0.4.10 从空环境安装

仅需自行准备 **Windows 64 位、Blender 4.5 LTS、MMD Tools、原版 Koikatsu（含 CharaStudio）和自己的 PMX 素材**。不支持 Sunshine。Windows 自带 PowerShell 5.1 与 .NET Framework 4 编译器用于构建本地探针及运行库；不需要 Unity Editor、Visual Studio、独立 Python、手工安装 SB3Utility 或开发者的环境 JSON。

1. 下载 `PMX2KK-Blender-0.4.10.zip`，在 Blender 的偏好设置中从磁盘安装并启用。GitHub 自动生成的 Source code ZIP 不是插件安装包。
2. 打开 3D 视图右侧 **KK** 面板，点击 **首次配置：选择 KK 并自动准备环境**，选择含 `Koikatu.exe` 的目录。保持 Blender 开启，等待“转换环境已生成”。首次需要连接 GitHub 下载固定版本 SB3Utility；下载校验失败会停止并保留日志，可重试。
3. 点击 **打开 KK 运行依赖**。退出 KK / Studio，将该目录内的内容复制到 KK 根目录。也可直接使用同一 Release 的 `PMX2KK-KK-Dependencies-0.4.10.zip`。首次安装依赖前备份已有 mod 环境，避免同一插件在不同子目录中重复安装。已有完整依赖的用户使用 Runtime 单独升级包即可，见下文。
4. 在 KK 面板导入 PMX，编辑后导出。将 `.zipmod` 放入 `KK/mods`，`.png` 放入 `KK/UserData/chara/female`，启动 KK / Studio 检查。

## 自动准备的内容

安装包包含固定版本的 BepInEx 5.4.23.6、KK BepisPlugins r21.1.4.1（Sideloader、ExtendedSave、SliderUnlocker 等）、KKAPI 1.48.1、ABMX 5.2.3、ResourceRedirector 2.1.0、ConfigurationManager 19.1 和 LitJSON 0.19.0。其原始压缩包、SHA-256、上游地址和许可证随插件保存。

SB3Utility 21.0.3 从其作者的 GitHub Release 自动下载并校验 SHA-256。没有取得其二进制再分发许可，因此本项目不镜像该工具；这不会增加手工配置步骤，但首次配置需要网络。7zr 解压器已随插件提供。

向导创建独立游戏目录，仅链接玩家安装中的 `abdata`、游戏 Data 目录，使用独立配置、存档和新下载的插件；不载入玩家已有卡或 mod。自动启动本体生成中性基础女性卡，再在 Studio 的 T 姿态中采集 44 个身体参数、头部骨架和嘴型。生成校准响应、绑定矩阵及本地原生材质模板；这些游戏资产只留在玩家本机，不上传。

环境保存在 Blender 用户配置目录的 `pmx2kk-environment` 下。校准环境会继续用于导出，不能在使用中删除或移动；也不能删除/移动它所引用的 KK。游戏安装或核心资源变更后重新运行首次配置。失败时点击打开环境日志；`status.json`、`Koikatu-calibration.log`、`CharaStudio-calibration.log`、各阶段 `.log`、`calibration-game/BepInEx/LogOutput.log` 可定位错误。本体和 Studio 按顺序启动，每个阶段先等待正常退出；退出超时自动回收本次进程，并确认进程组退出后才进入下一阶段。取消、禁用插件及 Blender 异常退出也会回收本次后台进程。

`process-events.jsonl` 记录启动、退出超时及退出确认；`owned-player.json` 只记录当前校准进程，正常结束后删除。重试时仅按该记录的私有路径、PID 和创建时间回收遗留进程，不按进程名关闭玩家自己的游戏。遇到游戏单实例冲突时，本次校准停止并回收自己的错误弹窗进程，不会在后台无限等待。

## 升级与限制

已有用户退出 KK / Studio，下载 `PMX2KK-Runtime-0.4.10.zip`，仅替换 `BepInEx/plugins/PMX2KK.SourceHeadBridge.dll` 并重启。旧 DLL 备份到 `plugins` 之外，避免重复加载。本包不覆盖 ABMX、KKAPI 或 BepInEx。Blender 同时升级 0.4.10，确保之后导出附带运行库 0.3.18。旧卡及 zipmod 无需重导，完整转换环境无需重新校准。

运行库动态识别当前加载的 ABMX，并验证实际接口；首次配置的独立环境仍固定为已测试的 5.2.3。缺少 ABMX、重复实现或接口不兼容时日志会明确报错；核心头部绑定继续保留，但身体与运动适配仍需有效依赖。日志中的 `PMX2KK ABMX resolved` 显示实际程序集，`core head bindings ready` 只说明基础绑定就绪，不能代替完整角色适配成功。

KKS 已验证恢复头部位置，但原版 KK 卡内的身体校准不适用于 KKS 身体。出现 `body topology mismatch` 时不要跳过检查，检查身体替换模组与导出时校准人体是否一致。不要将 KK 依赖包装入 KKS。

只验证 Windows、Blender 4.5 与原版 KK 女性角色。游戏需能够正常启动并具备 Direct3D 图形环境；向导不能修复损坏/缺失的游戏文件。游戏渲染与物理仍有原有逐角色检查限制，见 Blender README。

第三方源码另附 `PMX2KK-Dependency-Sources-0.4.10.zip`，普通使用不需要下载。第三方许可不受本项目非商业源码许可替代。
