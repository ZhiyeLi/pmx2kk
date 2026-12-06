# Third-party notices

`pmx2kk/vendor/msgpack/` contains the pure Python implementation from msgpack
1.2.4. Copyright (C) 2008–2011 INADA Naoki. It is licensed under the
[Apache License 2.0](licenses/Apache-2.0.txt); its upstream notice is retained
in `pmx2kk/vendor/msgpack/LICENSE`. No changes were made to these vendored files
for this release. Upstream: <https://github.com/msgpack/msgpack-python>.

Blender, mmd_tools, SB3Utility and Koikatsu are separately obtained. The setup
wizard downloads the pinned SB3Utility archive from its author's release;
SB3Utility binaries and proprietary game assemblies are not redistributed by this project. See the body-template exception below for mesh data included in 0.5.4.

Version 0.5.2 adds the official KKS variants of the same public dependency
projects. Exact binary hashes are in `setup/dependencies-kks.lock.json`; the
tagged corresponding sources are shared with the KK variants. KKS setup
downloads SB3UGS 26.3.1 from the author's `enimaroah-cubic/Sb3UGS` release;
KK keeps the separately pinned 21.0.3 tool. Both dependencies packages clearly
identify their target game and must not be mixed.

Version 0.4.6 additionally redistributes unmodified official releases of
BepInEx (MIT), BepisPlugins (LGPL-3.0), IllusionModdingAPI / KKAPI (LGPL-3.0),
ABMX (LGPL-3.0), BepInEx.ConfigurationManager (LGPL-3.0),
XUnity.ResourceRedirector / Common (MIT), and LitJSON (Unlicense).
Their exact versions, original release URLs and SHA-256 hashes are in
`blender/pmx2kk_export/setup/dependencies.lock.json`; license texts are in
`blender/pmx2kk_export/setup/licenses/` and both binary packages.
The separate `PMX2KK-Dependency-Sources-0.4.6.zip` release asset supplies their
corresponding tagged source archives, including the BepInEx.Harmony submodule.
`source-packages.json` records source hashes and original URLs. Upstream build
instructions and original copyright notices remain in those archives.

Transitive components include Harmony / HarmonyX (MIT), BepInEx.Harmony (MIT),
Mono.Cecil (MIT), MonoMod (MIT), UnityDoorstop (LGPL-2.1), and SharpZipLib
0.86.0.518 (GPL-2.0 with the upstream linking exception). Their license texts
and source archives are also supplied. The standalone 7zr.exe reduced decoder
26.04 identifies itself as public domain; its author is Igor Pavlov, source
is the 7-Zip LZMA SDK. This project does not modify these binaries.

These components remain separate DLLs/programs. Their licenses permit their
own modification and replacement; the project's noncommercial terms do not
restrict rights granted by the third-party licenses, including debugging
modified LGPL components. No license for third-party software is replaced by
the project license.

The noncommercial license in the repository root applies only to original
pmx2KK work. It does not relicense msgpack or any external dependency. Model
credits and restrictions are listed at the end of README.md and the user guide.

`docs/images/runtime/` contains unmodified screenshots captured in KK Studio
for the three documented examples. The source model authors and rights holders
are credited beside the galleries and in the model-source sections. These
images do not include character-card payloads. The project's code license does
not grant or replace rights to the depicted third-party characters, models or
game content; their original terms continue to apply.

The same msgpack implementation and its upstream notice are also retained in
`blender/pmx2kk_export/engine/vendor/msgpack/`. The Blender package includes the
full Apache 2.0 license separately. The runtime DLL contains only project code;
KK and Unity game assemblies remain external; the openly licensed dependencies are distributed separately as described above.
VRM Add-on export workflows informed the scene adapter design; no VRM source
code is bundled.

Version 0.5.1 adds the unmodified public KK releases of ModBoneImplantor 1.1.2
(MIT), UncensorSelector 3.12.2 (GPL-3.0), and OverlayMods 6.3 (LGPL-3.0).
Corresponding tagged sources and license texts are included with the dependency
source archive. The ModBoneImplantor SB3 template is the author's public modding
template, pinned by commit and SHA-256 in native-assets.lock.json.
The v1.1.2 tag does not contain a standalone license file; the supplied
modbone-LICENSE-current.txt is the upstream repository's MIT notice at
https://github.com/IllusionMods/ModBoneImplantor/blob/master/LICENSE .

The Blender package now also includes pinned Windows / CPython 3.11 wheels for
UnityPy and its dependencies. python-wheels.lock.json records official PyPI URLs,
versions and hashes. Their original wheel metadata and licenses are preserved;
the wheels are extracted privately, not installed into the user's Python.
tpk_ar has no upstream wheel for the pinned release: its unchanged pure Python
files are packaged from the verified PyPI sdist; the source archive, source hash
and packaging provenance are supplied. Python library licenses remain their own
(MIT/BSD/Apache-2.0/HPND as stated in each distribution's license files).
The selected game's calibration, stock resources and material templates are measured locally during setup/export. No player character snapshots, textures, cards or proprietary game assemblies are included in the Blender plugin. The authored body-template data added in 0.5.4 is described below.

Version 0.5.4 includes a derived mesh-data template from SAC Roastie 2 by SAC,
original pack `[SAC] Uncensor Selector Pack v0.9.2.zipmod` (manifest version
0.9.1), resource `chara/oo_base_sacroastie2.unity3d`. Provenance and exact hashes
are in `blender/pmx2kk_export/engine/native_bake/templates/sac_roastie2.json`.
The NPZ contains mesh geometry, UV/auxiliary channels, bind poses and weights;
it is not the complete zipmod and includes no textures or BP code. Each export
fits this data to the measured body. It remains third-party model content:
the repository code license does not relicense it or grant rights to the
underlying character/game assets. No new runtime BP dependency is introduced.
