# pmx2KK

📺 **[实机教程视频（哔哩哔哩）](https://www.bilibili.com/video/BV1ho1YzGEg9)**

**Blender 插件 0.5.5 · 新卡无需 PMX2KK 自有 DLL · Windows / Blender 4.5 LTS / KK 或 KKS**

将 PMX 导入 Blender，编辑当前角色后，直接导出配套的 `.zipmod` 与 `.png` 人物卡。无需先把修改后的场景导出回 PMX。新版保留源头模，按模型测量结果适配 KK 身体、肤色和颈部连接，默认同时输出原始模型卡与适配身体卡；衣发、饰品使用近似的原生物理。

首次使用只需自行安装 Blender、MMD Tools 和 KK 或 KKS；在插件中选择游戏目录，自动生成本机转换环境。额外开放依赖随包提供，SB3Utility 从上游 GitHub 自动下载并校验。首次需要联网，**不需要开发者的私有校准数据或手工制作环境 JSON**。见[从空环境安装](docs/SETUP-v0.5.5.md)。

## 下载与升级

**兼容方向：KK 环境导出的角色卡及资源可以用于 KK 和 KKS；KKS 环境导出的角色卡及资源只用于 KKS，不能直接放回 KK。** 需要同时支持两代时，请选择 KK 作为转换环境。

- [v0.5.5 Release](https://github.com/ZhiyeLi/pmx2kk/releases/tag/v0.5.5)
- [PMX2KK-Blender-0.5.5.zip](https://github.com/ZhiyeLi/pmx2kk/releases/download/v0.5.5/PMX2KK-Blender-0.5.5.zip)：在 Blender 中安装的通用插件，自动识别 KK / KKS。
- [PMX2KK-KK-Dependencies-0.5.5.zip](https://github.com/ZhiyeLi/pmx2kk/releases/download/v0.5.5/PMX2KK-KK-Dependencies-0.5.5.zip)：KK 标准社区依赖。
- [PMX2KK-KKS-Dependencies-0.5.5.zip](https://github.com/ZhiyeLi/pmx2kk/releases/download/v0.5.5/PMX2KK-KKS-Dependencies-0.5.5.zip)：KKS 标准社区依赖；两个依赖包不能混装。
- [PMX2KK-Dependency-Sources-0.5.5.zip](https://github.com/ZhiyeLi/pmx2kk/releases/download/v0.5.5/PMX2KK-Dependency-Sources-0.5.5.zip)：第三方对应源码及许可，普通用户无需安装。
- `SHA256SUMS.txt`：下载文件校验值。GitHub 自动生成的 Source code ZIP 是源码，不能作为 Blender 插件安装。

0.5.5 延续无需 `PMX2KK.SourceHeadBridge.dll` 的路线，仍需对应游戏版本的 ABMX、UncensorSelector、ModBoneImplantor 等公共插件。已有同名公共插件时补全缺失项，不要盲目降级。从 0.5.2 / 0.5.3 / 0.5.4 升级可继续使用已有正常的转换环境；本次不更换社区依赖版本。重新导出后内核修复才会应用到人物卡，插件不会删除旧卡仍依赖的 DLL。

## 使用流程

1. 安装并启用插件；首次导入 PMX 另需 MMD Tools。
2. 点击“环境配置”，选择自己的 KK 或 KKS 目录，等待自动准备完成；之后可使用“环境重配置”重新检查、部署全部依赖并测量游戏。
3. 在 3D 视图右侧 **KK** 面板导入 PMX，或选择已经导入的角色骨架。
4. 编辑网格、权重、UV、贴图和形态键后，点击 **导出 KK 人物**。
   自动识别骨骼失败时，修正弹出窗口中的红色项并点击“继续”；已选项保留，空项继续自动匹配。也可从 KK 侧栏打开“检查骨骼绑定”。
5. 将 `.zipmod` 放入目标游戏的 `mods`，配套 `.png` 放入 `UserData/chara/female`。默认同时生成 `角色.zipmod` / `角色.png` 与 `角色-KKBody.zipmod` / `角色-KKBody.png`；身体版需要同时安装两份 zipmod。补全缺少的对应游戏社区插件。
6. 头发位于**饰品第 1 槽**，可显隐和调整变换。安装 Material Editor 后，可在 **Material Editor (Face)** 中编辑 `PMX2KK_face_*` 材质的 `MainTex` 并保存人物卡。

详细操作与支持限制见 [0.5.5 发布说明](docs/RELEASE-v0.5.5.md)、[安装与升级](docs/SETUP-v0.5.5.md)、[Blender 使用说明](blender/README.txt)。

## 0.5.5 更新

- 优化环境配置，按钮改为“环境配置 / 环境重配置”；支持反复配置，每次强制检查并重新部署当前插件固定版本的依赖，成功后才切换环境，失败或取消保留之前可用的配置。
- 增强依赖完整性检查和自动修复：下载首次失败后最多重试 3 次（共 4 次尝试），下载校验通过后才替换缓存；修复缓存标记仍在但 `_brotli` 等实际文件缺失时无法恢复的问题。
- 修复部分衣物的半透明效果：保留贴图与材质 Alpha，分开绘制实心区域和半透明颜色，解决薄纱变为纯色、透过薄纱看到的身体局部消失以及实心绑带遮挡错误。
- 修复适配 KK 身体胸部上方的折线状纹理，正确区分辅助 UV 不同的重复顶点，保留原生材质通道。

保留两套人物卡输出和独立身体包。

| 人物卡 | 显示内容 | 需要安装的资源 |
|---|---|---|
| `角色.png` | 原始头模及 PMX 原有衣发/网格，不加载额外 KK 身体 | `角色.zipmod` |
| `角色-KKBody.png` | 相同角色资源，加上适配比例、肤色和颈部连接的 KK 身体 | `角色.zipmod` **和** `角色-KKBody.zipmod` |

第二套以外的主卡常用于独立头模操作，但不会自动删除 PMX 原有衣服、头发或身体网格。高级设置可取消“附带可选 KK 身体包”，只生成主卡。

导出时从当前模型生成拟合参考，在隔离游戏中自动测量补偿骨架、身体碰撞体、衣发物理链与接缝，再写入原生资源和标准卡数据。最终用不加载自有运行库的游戏检查模型、全部表情方向、接缝和碰撞参数。制作阶段内部使用的 DLL 不进入玩家交付包。

0.5.5 支持 KK / KKS 女性角色，也识别两者的 Gpack 安装目录。KK 导出可在 KK / KKS 使用；KKS 导出仅供 KKS 使用。校验覆盖单角色的加载与几何一致性，不代表已覆盖所有整合包插件组合及动作。运行时改肤色后的实时重着色、旧 DLL 附加碰撞迭代未迁移；接缝和颜色使用本次导出的烘焙结果。

物理采用 KK DynamicBone 近似，不能等价复现 PMX 六轴关节或布料自碰撞。大幅姿势下仍可能发生衣料拉扯、穿插和局部发束被碰撞顶起。本版没有自动减面，也不承诺任意角色无需人工检查。

## 源码结构

| 路径 | 内容 |
|---|---|
| `blender/pmx2kk_export/` | 0.5.5 场景导出前端 |
| `blender/pmx2kk_export/engine/` | 生成内部拟合参考的转换内核 |
| `blender/pmx2kk_export/engine/native_bake/` | 每次导出的原生资源、接缝和碰撞烘焙 |
| `blender/pmx2kk_export/engine/runtime/` | 制作阶段内部拟合运行库，不安装到玩家游戏 |
| `blender/tests/`、`blender/tools/` | 自动测试、诊断探针、发布构建脚本 |
| `pmx2kk/`、原有 `tests/`、`tools/` | 保留的 0.2.1 转换器；未用新版内核覆盖 |

[开发与构建](docs/DEVELOPMENT-v0.5.1.md) · [前端/内核边界](blender/docs/CORE-BOUNDARY.txt) · [0.2.1 历史版本说明](https://github.com/ZhiyeLi/pmx2kk/tree/v0.2.1)

## 许可与素材

自主代码和文档沿用 [pmx2KK Noncommercial Source License](LICENSE)：允许非商业使用、修改及按相同条款分享，商业使用需另获书面许可。这是源码可见的非商业项目，不宣称为 OSI 开源软件。第三方依赖使用各自许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

不分发玩家角色模型、贴图、人物卡、zipmod、私有校准数据或游戏程序集。自 0.5.4 起附带 SAC Roastie 2 派生网格模板用于身体细节适配，作者、来源和校验值见第三方声明；其素材权利不由本项目代码许可授予。转换后的资产仍受源素材作者规约约束。旧版展示图与署名仍见 [原有示例](examples/README.md)。

## 作者的话

本项目完全由GPT 6 Astra构建，由人工在生成中进行人工纠偏与事实性对齐。——我Vibe Coding。

实现功能的自动化总是让人兴奋的，不是吗？虽然KK已经是旧时代的遗老了，我们仍然希望它能够在新时代下得到焕新。VRChat看上去已经接过开源社区的接力棒了，虽然pmx模型此时此刻依然占据着主生态位。未来是谁的天下呢？我们拭目以待。
