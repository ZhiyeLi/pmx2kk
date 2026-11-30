# 0.4.5 / KK runtime 0.3.15 — 2026-11-30

发布 Blender 场景导出器，修复衣发跟随与低频摆振。详见 [发布说明](docs/RELEASE-v0.4.5.md) 和 [完整插件日志](blender/CHANGELOG.txt)。旧版源码保留在原目录。

# Changelog

## 0.2.1

- Fix eye/mouth skin rings through source UV projection and continuous hole filling.
- Bound and smooth native face fitting, share coincident seam displacement, and update normals.
- Import skin through uncompressed DDS mip chains; verify Unity ARGB32 format and payload.
- Preserve native face topology, UVs, 81 expression channels, accepted body fit and iris colors.
- Publish Chinese setup/user/developer guides, noncommercial source terms and three asset-free presets.

## 0.2.0 (local development)

- Normalize head/hair/accessories using eye/chin landmarks rather than accessory bounds.
- Fit body width from shoulders and transfer source skin/iris appearance to native KK parts.
- Store colored irises in KSOX card data and use canonical body/face sliders.

## 0.1 (local development)

- Establish the Blender inspection, native body/hair/head conversion and zipmod/card packaging workflow.
