# PMX2KK 0.5.1 安装与升级

需要 Windows x64、Blender 4.5 LTS、MMD Tools、原版 KK（包含 Studio）及自己的模型素材。不支持 KKS。

1. 在 Blender 从磁盘安装 `PMX2KK-Blender-0.5.1.zip` 并启用。
2. 新用户点击 KK 面板的“首次配置”，选择自己的 KK；依赖、基础卡、材质模板和测量由程序准备。首次需要从 SB3Utility 作者处下载固定版本工具。已有正常的 0.4.10 环境可以继续使用。
3. 在 KK 中补全缺少的公共插件。首次配置的 `KK-Dependencies-0.5.1` 目录及独立依赖包提供固定版本。已有插件时不要重复安装或盲目覆盖。
4. 导入 PMX，编辑，点击“导出 KK 人物”。等待原生烘焙与自动校验完成。PNG 放入 `UserData/chara/female`，zipmod 放入 `mods`。

0.5.1 新卡不需要 `PMX2KK.SourceHeadBridge.dll`。旧卡不会自动改变，需重新导出才能转为新路线。旧 DLL 可能仍被旧卡使用，导出器不会替玩家删除它；新卡的独立资源命名避免被旧 DLL 接管。

公共依赖包括 BepInEx、BepisPlugins、KKAPI、ABMX 5.2.3、UncensorSelector 3.12.2、ModBoneImplantor 1.1.2、OverlayMods 6.3，以及各自依赖。精确版本、哈希、上游地址、许可随包附带。Python 资源库的固定 Windows / Python 3.11 wheel 随包提供，自动解压到私有目录，不需 pip 或独立 Python。SB3Utility 由向导自动取得；不需 Unity Editor 或 Visual Studio。

每次导出从当前 Blender 快照重新生成拟合参考。程序在私有游戏副本中顺序完成参考采集、原生骨架比较、补偿骨架采集和无自有 DLL 的输出校验。仅链接本机游戏资源；使用自己的插件、卡和 mod 目录，不载入玩家已有卡或整合包插件。每步确认退出后才启动下一步；取消、失败和宿主退出由进程组回收。进程冲突会停止并关闭本次后台实例，不会反复启动，也不会监视或关闭玩家进程。

导出过程中会短暂使用内部旧内核取得拟合参考，但其 DLL 只留在工作目录，不进入玩家交付包。完成后自有采集插件停用。最终交付始终是一对 PNG + zipmod。

失败日志位于输出目录的 `.pmx2kk-work/export-...`：`export.log`、`task-status.json`、`work/<key>/native-bake`。其中 `process-events.jsonl` 和各阶段 `result.json` 记录进程退出确认；`validation.json` 记录实际加载、形态键、接缝及碰撞检查。

碰撞使用按源模型校准的原生 DynamicBone 胶囊体；颈部接缝使用烘焙形态键与蒙皮。运行中改肤色后的实时重新调色、旧 DLL 的附加物理迭代未迁移。服装仍是一个上衣槽，原生物理和视线为近似，极限姿势可能穿插或拉扯。自动校验不能代替逐角色姿势、表情和外观验收；没有宣称覆盖所有整合包版本。

旧 Blender 项目无需再导出为 PMX；通过插件导入并保存的语义、当前编辑的网格与形态键仍作为来源。当前动作/表情预览不作为静止模型烘焙。
