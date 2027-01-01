<p align="center"><b>简体中文</b> · <a href="README.en.md">English</a></p>

![MMD Atelier](docs/promo/hero.png)

<h1 align="center">MMD 工坊</h1>
<p align="center"><strong>换了角色，也能留住原镜头里的眼神。</strong></p>
<p align="center">
  <a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Win64.zip"><img alt="Download for Windows x64" src="https://img.shields.io/badge/Windows_x64-Download_v1.2.1-00786F?style=for-the-badge"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-346794?style=for-the-badge"></a>
  <a href="https://github.com/Shuguang1917/MMDAtelier/releases/tag/v1.2.1"><img alt="Release notes" src="https://img.shields.io/badge/v1.2.1-Release_notes-37465A?style=for-the-badge"></a>
</p>
<p align="center"><a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Win64.zip">下载便携版</a> · <a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/SHA256.txt">SHA-256</a> · <a href="docs/实测报告.txt">实测记录</a> · <a href="https://github.com/Shuguang1917/MMDAtelier/issues">反馈问题</a></p>

原本对准眼睛的特写，换成矮一点的角色后，画面里可能只剩额头。工坊根据两个 PMX 模型的骨骼比例和动作调整相机位置与距离。你可以拖动分隔线检查同一帧，再把镜头导出为可继续编辑的 VMD。

![Lumi 示例工程第 92 帧，左侧原镜头，右侧适配后](docs/images/分屏对比.png)

*Lumi 示例 · 第 92 帧。先看眼睛落在画面什么位置，再看头顶还剩多少空间。*

## 认识 Lumi

![Lumi 在工坊里的正面、侧面与背面](docs/images/Lumi.png)

[下载 Lumi 模型包 · PMX + Blender 4.2](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/Lumi-1.2.1-PMX-Blender.zip) · [查看眨眼特写](docs/images/Lumi特写.png) · [建模脚本](build/demo.py)

Lumi 是为工坊制作的原创角色。侧马尾用两段骨骼驱动，眨眼时眼睑沿眼眶合拢。试着从第 35 帧逐帧走到 40 帧，再回到第 92 帧看特写。模型有 61 根骨骼、15 个表情和 24 个材质。

在 MMD 里，把两张 PNG 留在模型旁。原镜头配 `Lumi_Ref.pmx`，给 `Lumi.pmx` 换镜头时先在工坊做适配。Blender 文件已嵌入贴图，可编辑网格、FK 骨架与形态键。脚部 IK 与 Bullet 物理请用 PMX 在 MMD 中查看。

## 第一次打开

支持 Windows 10 / 11 x64，需要 .NET Framework 4.8 和 Microsoft Edge WebView2 Runtime。程序未签名。完整解压便携包，保留相邻目录和 DLL，运行 `MMDAtelier.exe`。无需另装 Python。

打开内置示例，按空格暂停，输入帧号 `92`，点「对比」，左右拖动分隔线。按 F1 查看使用说明。

## 用自己的素材适配镜头

按 **Ctrl + I** 导入素材。两个 VMD 放反时，先核对下表。

| 素材槽 | 放什么 |
| --- | --- |
| 目标模型 | 这次要出镜的 PMX |
| 参考模型 | 原镜头使用的 PMX。不确定时点放大镜核对候选 |
| 角色动作 | 包含骨骼和表情的动作 VMD |
| 相机镜头 | 包含相机关键帧的 VMD |

1. 选「仅镜头」和「智能构图 · 原关键帧」，保留原镜头的编辑节奏。
2. 打开「构图巡检」定位出画片段。整段太近就拉远镜头，只有一段偏高就单调该段的垂直偏移。
3. 遇到快速下蹲或跳跃，试用「逐帧补偿」。还要手调时，在「高级」里试用「智能精简」并复查转场。
4. 导出后，在 MMD 工程副本的相机模式载入 `镜头.vmd`。仅镜头模式沿用原动作。联动导出时还要给角色载入配套的新动作。

**Ctrl + S** 保存的 `.mmda` 只引用本机素材路径。导出默认放在「文档 / MMD 工坊导出」，顶栏时钟可查历史记录。

## 60 / 120 帧预览

在 **设置 → 预览性能 → 预览帧率上限** 选择档位。想看清快速转身时手腕和发梢的运动，可以先试 60 帧。

| 设置 | 影响 |
| --- | --- |
| 15 / 24 / 30 帧 | 默认 30。复杂场景可降低刷新频率，动作速度不变 |
| 60 / 120 帧 | 播放时插值显示帧间姿势。实际刷新受屏幕、WebView2 和设备负载限制 |
| Bullet 2.75 物理预览 | 在「镜头适配 → 高级」单独开启，默认关闭。30 / 60 / 120 Hz 控制模拟步长 |
| VMD 时间轴 | 始终按每秒 30 帧定位，暂停回到整数帧。预览插值和物理模拟都不会写进 VMD |

**想让发梢和衣边更平滑**，在同一页将「模型抗锯齿」设为「硬件 · MSAA」或「高清 · MSAA + 超采样」。自动档优先使用硬件。流畅和骨架档会关闭抗锯齿。把鼠标悬停在预览右下角可查看实际采样。

**发饰静止时仍在抖**，先用 60 Hz 物理预览，必要时试 120 Hz。新版让锁轴保持约束，并限制过硬弹簧的单步回弹。30 Hz 档遇到细小动态刚体时会自动分两步计算。极轻的饰品仍可能抖动。

![预览性能设置，选中 120 帧](docs/images/预览性能.png)

## 从构图检查到工程交付

| [构图巡检](docs/images/构图巡检.png) | [时间轴](docs/images/时间轴.png) |
| --- | --- |
| ![构图巡检](docs/images/构图巡检.png) | ![时间轴](docs/images/时间轴.png) |
| 按分镜回看可能出画的位置 | 对照动作和镜头检查关键帧 |
| **材质分组** | **工程体检** |
| ![材质分组](docs/images/材质分组.png) | ![工程体检](docs/images/工程体检.png) |
| 整理模型里的材质名称与分组 | 交付前检查素材引用 |

还可以[整理贴图](docs/images/贴图整理.png)、[映射轨道](docs/images/轨道映射.png)、[标记节拍](docs/images/节拍标记.png)或[切换动态主题](docs/images/动态主题.png)。

## 为什么回到 MMD 还要复查？

工坊可预览 Toon、球面贴图、描边、VMD 灯光和自阴影。共享 Toon 与部分变形仍有近似。手臂避碰使用简化骨骼，碰撞计数为零时，手指仍可能穿过衣物。请在 MMD 中从动作开始连续播放，重点看手腕、衣发、翅膀和 MME 效果。

<details>
<summary>从源码构建与测试</summary>

解压 [Source.zip](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Source.zip)，在根目录打开 Windows PowerShell。包内已附离线构建依赖。

~~~powershell
.\build\compile.ps1 -Release
.\build\runtime314\python.exe -B -I -X utf8 .\tests\regress.py
.\MMDAtelier.exe
~~~

退出程序后，构建测试版并运行桌面预览测试。

~~~powershell
.\build\compile.ps1
.\tests\desktop.ps1 -Test physics.js
~~~

[构建说明](构建说明.txt) · [第三方许可](licences/)

</details>

反馈时请附版本、显卡、预览档位、问题帧号和复现步骤。请遮住本机路径，只分享有权公开的素材。

## 许可证

工坊的原创代码和文档文字采用 [MIT 许可证](LICENSE)，允许商用、修改和再分发。分发副本或实质性部分时请保留版权和许可声明。Lumi 模型、美术素材与第三方组件的范围见[授权说明](LICENSE-NOTICE.md)和[第三方声明](licences/第三方说明.txt)。

独立非官方项目。[初音未来主题插画](docs/promo/)由 AI 生成，仅用于宣传。软件未附带初音未来模型、MMD 本体或视频编码器。
