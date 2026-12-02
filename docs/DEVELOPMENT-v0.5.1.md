# 0.5.1 构建与验证

目标为 Windows x64 / Blender 4.5 LTS / 原版 KK 女性角色。维护者可使用 Blender 自带 Python 3.11；最终用户不需要独立 Python、Unity Editor 或 Visual Studio。

```powershell
python blender/tools/fetch_dependencies.py --sources work/third-party-sources
python blender/tools/build_release.py --sources work/third-party-sources
```

构建器输出 Blender 安装 ZIP、公共 KK 依赖 ZIP、依赖源码 ZIP 和 SHA256SUMS.txt，不再接受 `--runtime`，不再生成自有 Runtime 安装包。上游发布输入按固定 SHA-256 校验。Python wheels 位于 `setup/wheels`；tpk_ar 从固定源包通过 `source_wheel.py` 无修改、确定性打包。SB3Utility 仍由用户首次配置从上游获取。

`engine/native_bake/pipeline.py` 是整合入口。每次导出在独立目录中执行四轮串行采集：含内部转换运行库的拟合参考、无运行库的基线、骨架补偿后的基线、最终原生资源校验。采集 DLL 只用于制作阶段；完成或异常后停用。最终模型依赖社区插件读取普通资源和卡数据。

不允许将开发机快照、角色名称、特定顶点编号或手工偏移写进迁移算法。所有原始资产和测量由本次模型生成；新的接缝点、材质归属、骨架补偿和碰撞形状依据实际几何推导。

## 验证

创建新的空目录并在启动 Blender 前设置 `BLENDER_USER_CONFIG`、`BLENDER_USER_SCRIPTS`、`BLENDER_USER_EXTENSIONS`，避免污染真实配置。

```powershell
blender.exe --background --factory-startup --python-exit-code 1 --python blender/tests/package_install.py
blender.exe --background --factory-startup --python-exit-code 1 --python blender/tests/first_run_smoke.py -- blender/output/PMX2KK-Blender-0.5.1.zip private-input.json work/first-run-test
python blender/tests/setup_helpers.py
python blender/tests/test_io.py
python blender/tests/process_lifecycle.py
```

`private-input.json` 指定 `original_game`、`mmd`、`source`。省略 `environment` 时实际执行首次配置；指定已有环境时只验证导出，不能称为空环境测试。脚本实际安装公开 ZIP、导入 PMX，检查场景不变，再执行完整导出。`native-bake/validation.json` 验证加载、骨骼、全部表情坐标、接缝和实际碰撞体，但不能证明所有动作下的外观质量。

使用 `process-events.jsonl` 和各阶段 `result.json` 核对退出。不可只检查 complete.txt，不可通过改名游戏或强制多个实例绕开单实例限制。只清理本次拥有的进程。

游戏内人工检查仍需覆盖换装、表情、视线、抬臂、转头及大幅腿部动作。旧诊断探针针对旧 DLL，不能直接作为 0.5.1 的原生物理验收器。运行时改肤色后的自动重着色及旧附加碰撞迭代不在本版功能中。
