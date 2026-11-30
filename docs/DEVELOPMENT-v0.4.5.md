# Blender 插件开发与构建

从仓库根目录执行：

```powershell
python blender/tools/build_release.py
New-Item -ItemType Directory -Force blender/output
& blender/pmx2kk_export/engine/runtime/build.ps1 -Game 'C:/Games/Koikatsu' -Output "$PWD/blender/output/PMX2KK.SourceHeadBridge.dll"
python blender/tools/build_release.py --runtime blender/output/PMX2KK.SourceHeadBridge.dll
```

第一次命令仅生成通用 Blender ZIP；`--runtime` 额外打包已构建的 DLL 和安装说明。不自动安装到游戏、不下载或复制游戏依赖。编译需要用户本地原版 KK 与相匹配的依赖。普通 Python 3 可打 ZIP，运行插件需要 Blender 4.5。

基础测试：

```powershell
New-Item -ItemType Directory -Force blender/work, blender/reports
python blender/tests/test_io.py
python blender/tests/test_process_job.py
& 'C:/Tools/Blender/blender.exe' --background --factory-startup --python-exit-code 1 --python blender/tests/blender_contracts.py
& 'C:/Tools/Blender/blender.exe' --background --factory-startup --python-exit-code 1 --python blender/tests/physics_contracts.py
```

通用安装包可在独立 `BLENDER_USER_CONFIG`、`BLENDER_USER_SCRIPTS`、`BLENDER_USER_EXTENSIONS` 目录中运行 `blender/tests/package_install.py` 验证。不要将该安装测试指向日常 Blender 配置。

测试使用合成数据；不需要公开模型卡。物理动态验收的 C# 探针及操作说明见 `blender/tools/README.md`。不要用旧版保形探针评价已撤回的算法。

本次发布保持已验证的产品代码逐字节一致；发布整理仅修改文档、构建/验证脚本及探针工作目录配置。没有同步覆盖根目录旧版 `pmx2kk/` 或其他独立核心工程。
