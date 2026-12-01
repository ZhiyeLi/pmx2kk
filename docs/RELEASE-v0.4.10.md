# Blender 0.4.10：ABMX 兼容性与头部定位修复

同一张人物卡在某些安装环境中出现脸部错位，原因是旧运行库强引用特定 ABMX 程序集，依赖解析失败连带阻止了头部绑定初始化。运行库 **0.3.18** 移除该编译期依赖，动态对接实际已加载的 ABMX。用户已确认只替换 DLL 即恢复。

兼容按实际类型、方法、参数及字段校验；缺少或不支持的接口明确报告。头部基础绑定先独立初始化，运动适配失败只撤回自己的运动钩子，避免再次连带破坏头部。身体拓扑、骨骼顺序和校准数据也在修改前检查。没有按角色名称设置例外，没有改动碰撞或衣发惯性公式。

首次配置仍在独立校准环境使用固定测试依赖 **ABMX 5.2.3**。玩家已有环境不必更换为该版本，新 Runtime 升级包只替换我们的 DLL，不覆盖 ABMX、KKAPI 或 BepInEx。

## 升级

1. 退出 KK / CharaStudio，下载 `PMX2KK-Runtime-0.4.10.zip`，替换其中的 `BepInEx/plugins/PMX2KK.SourceHeadBridge.dll`。旧 DLL 备份放到 plugins 目录之外，仅保留一份插件，再启动游戏。
2. Blender 安装 `PMX2KK-Blender-0.4.10.zip`，使后续导出使用新运行库。
3. **已有卡和 zipmod 无需重导，完整转换环境无需重新校准。** 首次安装依赖才需要完整的 KK Dependencies 包。

## 验证范围

已验证 KKABMX 5.2.3 与 KKSABMX 5.0.5 接口。原版 KK 中用同一张既有小刻卡完成多姿势、视线和表情加载检查；5 项独立适配器夹具通过。最终 Blender ZIP 完成干净配置安装与 PMX 导入、导出检查。详见[验证记录](https://github.com/ZhiyeLi/pmx2kk/blob/v0.4.10/docs/VALIDATION-v0.4.10.md)。其他版本按接口校验，不承诺所有历史或未来版本。

KKS 复现样例的头部已恢复，但 KK 的 8,302 顶点身体校准与 KKS 的 8,387 顶点人体不同，身体适配会明确停止。**本版仍不支持完整 KKS 导出与身体适配；不要向 KKS 安装 KK 依赖包。**

## 附件

- `PMX2KK-Blender-0.4.10.zip`：Blender 插件。
- `PMX2KK-Runtime-0.4.10.zip`：已有环境升级用的运行库 0.3.18。
- `PMX2KK-KK-Dependencies-0.4.10.zip`：首次安装用的运行库与固定开放依赖。
- `PMX2KK-Dependency-Sources-0.4.10.zip`：第三方对应源码及许可，普通使用无需安装。
- `SHA256SUMS.txt`：附件校验值。

游戏资源、源模型、纹理、校准数据和测试人物卡不随 Release 分发。此前的物理近似、大幅动作穿插及逐角色检查限制继续存在。
