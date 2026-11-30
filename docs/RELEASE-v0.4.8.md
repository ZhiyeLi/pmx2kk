# Blender 0.4.8：修复面部表情轴向与分件错配

修复闭眼、张嘴等表情朝脸部纵深变形的问题。FBX 导入时，中性网格应用了节点旋转，表情位移却仍保留在原坐标系，造成 Y/Z 轴错位。另修复相同顶点数的材质部件被错误匹配，覆盖眉毛等形态键的问题。

现在从当前 Blender 场景生成统一 Unity 局部坐标的形态键，按明确顶点索引写入全部 115 个通道；写入前检查材质分段、顶点位置和 UV。布局不符就中止导出，避免产生损坏人物卡。没有角色专用补丁，也没有更改身体、蒙皮或物理参数。

同时修复覆盖安装后的 `cannot import name 'launch_owned_process'`：重新载入插件自己的 Python 子模块，避免新旧版本混用。已测试同一 Blender 会话内从失败安装恢复，并保留场景与角色设置。

## 升级

安装 **PMX2KK-Blender-0.4.8.zip**，重新导出角色，成对替换 `.png` 与 `.zipmod`。**旧资源中的错误形态键不能通过单独更新 DLL 修复。** 已有正确配置的转换环境可直接使用，无需重新校准。

KK 运行库仍为 **0.3.16**，已有对应运行依赖不必替换。首次安装仍只需自行准备 Windows、Blender 4.5 LTS、MMD Tools、原版 KK（含 Studio）及素材；额外依赖的自动准备流程不变。

## 下载

- `PMX2KK-Blender-0.4.8.zip`：Blender 插件。
- `PMX2KK-KK-Dependencies-0.4.8.zip`：首次安装所需 KK 运行库与开放依赖。
- `PMX2KK-Dependency-Sources-0.4.8.zip`：第三方对应源码及许可，普通使用无需下载。
- `SHA256SUMS.txt`：文件校验值。

验证范围与限制见 [验证记录](https://github.com/ZhiyeLi/pmx2kk/blob/v0.4.8/docs/VALIDATION-v0.4.8.md)。游戏资源、模型及测试人物卡不随 Release 分发。
