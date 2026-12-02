# 开发诊断工具

0.5.1 的构建入口及自动化测试见 [开发与验证](../../docs/DEVELOPMENT-v0.5.1.md)。下面保留的动态诊断探针针对旧自有运行库；不能将它们的旧报告当作新原生资源路线的验收结果。

`build_stress_probe.ps1 -Game <自己的KK目录>` 编译 SceneExportValidation 探针，输出到本目录上一级的 `work/`。探针仅用于隔离测试副本，会载入角色、改变姿势和截屏，不应装到日常游戏环境，也不随 Release 安装包分发。

启动测试游戏前设置环境变量 `PMX2KK_AUDIT_ROOT` 为可写的绝对工作目录；未设置则使用测试游戏下的 `PMX2KK-Audit`。在其中创建 `work/regression0310` 和 `reports/regression0310`。向 `work/regression0310/request.json` 写入 `{"card":"自己的完整卡路径","label":"maker-rock","follow":true}`，探针将运行相应 Maker/Studio 检查。需要游戏中已安装该卡的配套资源、0.3.15 运行库以及探针所引用的依赖。

`FollowAudit45.cs` 是本轮验收；同一 partial class 的旧诊断方法也保留，以便编译。`ShapeAudit44` 针对已撤回的保形实现，不应用于新运行库。`analyze_follow045.py <label>` 汇总 `reports/regression0310/<label>` 的骨骼旋转。完整场景、卡、VMD 和本机路径编排没有公开提供，因此探针不是无人值守下载即跑的通用回归数据集。

`CollisionPerf042.cs` 保存单独的逐帧性能探针源码。与质量探针分开使用，正常游戏时钟才用于 FPS；固定模拟帧率只用于比较形变。
