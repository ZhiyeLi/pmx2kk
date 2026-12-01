# 0.4.10 构建与回归

最终用户不需要开发工具。本页面向复现发布包的维护者，Python 可以使用 Blender 自带版本；运行库编译使用 Windows 自带的 .NET Framework 4 csc。

## 发布输入

```powershell
python blender/tools/fetch_dependencies.py --sources work/third-party-sources
powershell -NoProfile -ExecutionPolicy Bypass -File blender/pmx2kk_export/engine/runtime/build.ps1 -Game "本机隔离校准游戏目录" -Output "完整输出路径/PMX2KK.SourceHeadBridge.dll"
python blender/tools/build_release.py --runtime "完整输出路径/PMX2KK.SourceHeadBridge.dll" --sources work/third-party-sources
```

`fetch_dependencies.py` 检查固定 SHA-256，准备 `setup/packages` 及对应源码。构建器拒绝未列入清单的二进制或校验不符的依赖。SB3Utility 不打进发布包，由首次配置从上游获取；7zr 的固定哈希拒绝上游地址被替换后的未知文件。发布输入应保留归档以复现历史版本。

游戏运行库与校准探针只引用用户本机的 KK / Unity 程序集，输出只包含项目自己的代码。发布包不能带入 `environment.json` 实测配置、游戏 bundle、基础卡、校准缓存或源角色。

## 空环境验收

先创建三个空目录，分别设置 `BLENDER_USER_CONFIG`、`BLENDER_USER_SCRIPTS`、`BLENDER_USER_EXTENSIONS`，再启动 Blender。必须在进程启动前创建目录，避免 Blender 回落到真实用户配置。

```powershell
blender.exe --background --factory-startup --python-exit-code 1 --python blender/tests/package_install.py
blender.exe --background --factory-startup --python-exit-code 1 --python blender/tests/first_run_smoke.py -- blender/output/PMX2KK-Blender-0.4.10.zip private-input.json work/first-run-test
python blender/tests/setup_helpers.py
```

`private-input.json` 只指定 `original_game`、`mmd`（已安装 MMD Tools 的目录）、`source`（测试 PMX）；不需要也不应提供作者的校准路径。首次测试通过实际安装 ZIP、启用插件、调用首次配置操作、持久化偏好设置、导入 PMX 和导出完成。测试确认场景数据未被改写，并核对空后发列表和卡引用匹配。

游戏内测试探针仍见 `blender/tools/build_stress_probe.ps1`。在隔离环境安装配套 zipmod 与新运行库，设置 `PMX2KK_AUDIT_ROOT`，只向有 owner PID 的测试实例发送请求。验证嘴型、视线、原生物理和材质；生成文件并不代替实际游戏加载。

完整依赖版本见 `blender/pmx2kk_export/setup/dependencies.lock.json`，对应源码见同目录 `source-packages.json`。隔离校准环境固定使用 ABMX 5.2.3。游戏运行库通过 AbmxCompatibility50 动态解析已加载实现；不允许重新加入对 KKABMX / KKSABMX / KKAPI / KKSAPI 的编译引用。新增接口分支前必须验证真实游戏钩子，不能只验证编译通过。

## 后台进程回归

`python blender/tests/process_lifecycle.py` 在 Windows 编译并运行临时进程夹具，验证正常退出、完成后仍挂起、错误、超时、单实例弹窗、父进程退出后子进程仍活着、所有者崩溃、记录恢复、PID 复用防护及其它进程不受影响。测试不启动玩家的游戏。

`blender/tests/setup_lifecycle.py` 通过实际 ZIP 和首次配置操作测试取消、禁用、重复配置及各阶段退出记录；使用独立 Blender 配置目录。外部测试驱动还应终止自己启动的测试 Blender，检查其已记录的校准子进程退出。每次测试必须在 finally 中清理自己的进程并等待退出，不可只检查 complete.txt。

Windows Job Object 在子进程恢复运行前建立；进程组清理同时等待具体成员进程句柄和活动进程计数。相关系统行为见 [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) 与 [ResumeThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-resumethread)。不要新增修改 app.info、重命名游戏或绕过单实例限制的逻辑。

## 表情与覆盖安装回归

`source_shapes_roundtrip.py JOB` 重新打开生成的 Unity bundle，逐顶点核对所有 115 个通道及中性网格。`source-head-shapes.bin` 保存当前场景的 Unity 局部坐标形态键；后端按显式索引写入，并检查各材质顶点数、位置、UV 和非有限值，不能退回按顶点数猜测分件的旧方法。测试必须覆盖同顶点数的双侧眉毛等部件。

`package_upgrade.py -- old.zip broken.zip fixed.zip` 在同一 Blender 进程重现旧版覆盖安装失败，再检查新版恢复、直接 reload、禁用和重启用，以及场景属性保留。进程生命周期测试继续执行。`first_run_smoke.py` 的测试配置可用 `environment` 指定已单独验证的校准环境来仅测试导出；该模式不能声称重新验证了首次配置。

## 控制骨权重回归

`python blender/tests/skin_weights.py` 验证预算、祖先关系、邻域支持、显式覆盖与保留拒绝。`python blender/tests/skin_weights_regression.py JOB --expected-changes N` 对已捕获的材质网格复查；必须包含曾失败样例与正常样例。算法仅限三根躯干/头部目标的共同祖先控制骨，未映射比例不超过 3%，主要变形目标贡献不低于 80%，两圈网格边内有两个原本干净且支持同一主要目标的顶点。决策不将修复结果再次当作邻域证据。模型名称、哈希、顶点编号和身体尺寸不能作为触发规则。

## 颈部取样回归

用分材质脸颈且重建后身体遮罩峰值低于 0.7 的样例测试游戏加载。`bridge.json` 的 `ColorReport` 应报告有效头部/身体样本和实际门槛；正常模型仍用 0.7。检查 `Ready`、姿势截图及原生身体/附属物接入，并确认测试进程退出。仅构建通过不足以覆盖此运行时错误。

## ABMX 兼容性回归

`python blender/tests/abmx_compatibility.py` 编译真实适配器和独立托管夹具，测试程序集身份变化、依赖缺失、方法缺失、字段类型错误，并覆盖参数枚举、方法重载与饰品过滤。夹具不替代实际游戏测试。

用原卡和 zipmod 在独立 KK / KKS 环境加载同一运行库，核对 ABMX 解析、头部基础钩子和完整适配三层状态。KKS 的头部恢复与身体拒绝必须分别记录；不得以截图生成或程序退出代替 `Ready=true`。本版真实矩阵与限制见 VALIDATION-v0.4.10.md。

发布构建还输出 Runtime 单独升级包。确认它只包含项目 DLL、README 和 LICENSE；该 DLL 必须与完整依赖包及实测候选文件的 SHA-256 一致。发布前核对全部产品源码与 source-manifest.json，发布后匿名下载并校验所有附件。
