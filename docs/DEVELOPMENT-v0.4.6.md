# 0.4.6 构建与回归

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
blender.exe --background --factory-startup --python-exit-code 1 --python blender/tests/first_run_smoke.py -- blender/output/PMX2KK-Blender-0.4.6.zip private-input.json work/first-run-test
python blender/tests/setup_helpers.py
```

`private-input.json` 只指定 `original_game`、`mmd`（已安装 MMD Tools 的目录）、`source`（测试 PMX）；不需要也不应提供作者的校准路径。首次测试通过实际安装 ZIP、启用插件、调用首次配置操作、持久化偏好设置、导入 PMX 和导出完成。测试确认场景数据未被改写，并核对空后发列表和卡引用匹配。

游戏内测试探针仍见 `blender/tools/build_stress_probe.ps1`。在隔离环境安装配套 zipmod 与新运行库，设置 `PMX2KK_AUDIT_ROOT`，只向有 owner PID 的测试实例发送请求。验证嘴型、视线、原生物理和材质；生成文件并不代替实际游戏加载。

完整依赖版本见 `blender/pmx2kk_export/setup/dependencies.lock.json`，对应源码见同目录 `source-packages.json`。ABMX 固定为 5.2.3：升级到新内部接口前必须重新验证运行库钩子，不能只验证编译通过。
