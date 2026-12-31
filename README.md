# MMD 工坊 · MMD Atelier

Windows 本地 MMD 制作辅助工具，围绕换角色后的镜头适配设计。导入 PMX 模型、角色动作和相机 VMD，在同一个工程中对比分镜、检查构图并导出修正后的镜头。

![使用 Lumi 示例对比镜头](docs/images/分屏对比.png)

## 快速体验

1. 在 Windows 10 或 11 x64 上准备 .NET Framework 4.8 和 WebView2 Runtime。
2. 在仓库根目录用 Windows PowerShell 运行下方命令。仓库包含离线构建所需的 Python 运行时和依赖。
3. 打开 Lumi 示例，切换「原镜头」「对比」「适配后」，调整距离与垂直偏移，导出镜头 VMD。
4. 在 MMD 工程副本中加载导出的镜头，复核物理、遮挡与特效。工坊的实时预览用于检查构图，最终画面以 MMD 为准。

~~~powershell
.\build\compile.ps1 -Release
.\MMDAtelier.exe
~~~

## 工作台

- 镜头与动作适配、分镜巡检、时间轴和批量处理
- 材质翻译与分组、贴图整理、轨道映射、节拍标记和工程体检
- Monet 动态配色、高分屏显示、流畅及骨架预览

**1.1.1** 修正了带 IK 辅助骨骼的袖口和上臂在预览中发生错位的问题。预览修正不改写 PMX 或 VMD 文件。

可通过环境变量 MMD_ATELIER_MODEL_DIR 指定本地参考模型库，默认使用用户目录下的 Documents\MMDAtelier\Models。另保留 Documents\MMDfit\参考模型 搜索目录。请勿提交自己的模型、动作、音乐或含本机路径的工程。

## 测试与文档

~~~powershell
.\build\runtime314\python.exe -B -I -X utf8 .\tests\regress.py
~~~

[构建说明](构建说明.txt) · [图文手册（下载后打开）](docs/使用说明.html) · [1.1.0 实测报告](docs/实测报告.txt) · [第三方许可](licences/)

本仓库包含 Lumi 示例，不包含 MMD 主程序、视频编码器或个人素材库。
