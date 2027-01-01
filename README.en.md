<p align="center"><a href="README.md">简体中文</a> · <b>English</b></p>

![MMD Atelier](docs/promo/hero.png)

<h1 align="center">MMD Atelier</h1>
<p align="center"><strong>Keep the eyes in frame when you change characters.</strong></p>
<p align="center">
  <a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Win64.zip"><img alt="Download for Windows x64" src="https://img.shields.io/badge/Windows_x64-Download_v1.2.1-00786F?style=for-the-badge"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-346794?style=for-the-badge"></a>
  <a href="https://github.com/Shuguang1917/MMDAtelier/releases/tag/v1.2.1"><img alt="Release notes" src="https://img.shields.io/badge/v1.2.1-Release_notes-37465A?style=for-the-badge"></a>
</p>
<p align="center"><a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Win64.zip">Portable ZIP</a> · <a href="https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/SHA256.txt">SHA-256</a> · <a href="docs/实测报告.txt">Test notes (Chinese)</a> · <a href="https://github.com/Shuguang1917/MMDAtelier/issues">Issues</a></p>

A close-up framed for a tall dancer can land on a shorter character’s forehead. MMD Atelier uses the proportions of two PMX skeletons and the motion to adjust the camera’s position and distance. Compare the same instant with a draggable divider, then export an editable camera VMD for MikuMikuDance.

![Lumi at frame 92 with the original camera on the left and the fitted camera on the right](docs/images/分屏对比.png)

*Lumi demo · Frame 92. Compare the eye line and the space above the head.*

## Meet Lumi

![Lumi in Atelier, front, side and back](docs/images/Lumi.png)

[Get Lumi · PMX + Blender 4.2](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/Lumi-1.2.1-PMX-Blender.zip) · [Blink close-up](docs/images/Lumi特写.png) · [Model generator](build/demo.py)

Lumi is Atelier’s original demo character. Two bones drive her side ponytail. Step through frames 35–40 to inspect the eyelids closing over the eyes, then jump to frame 92. Both PMX sizes have 61 bones, 15 morphs and 24 materials.

Keep both PNG files beside the models. The original camera fits Lumi_Ref.pmx. Fit it to Lumi.pmx in Atelier before loading the new camera in MMD. The Blender file includes packed textures, an editable mesh, FK rig and shape keys. Use the PMX version in MMD for leg IK and Bullet physics.

## Try the demo

Windows 10 / 11 x64 requires .NET Framework 4.8 and Microsoft Edge WebView2 Runtime. The app is unsigned. Extract the entire portable ZIP and run `MMDAtelier.exe` alongside its folders and DLLs. Python is bundled. The interface is in Simplified Chinese.

Open the built-in demo, press Space to pause, enter frame `92` and click **对比** (Compare). Drag the divider left and right. F1 opens the Chinese manual.

## Fit your first shot

Press **Ctrl + I** to import assets. Use the labels below to distinguish the two VMD slots.

| Interface label | File |
| --- | --- |
| 目标模型 · Target | PMX of the new performer |
| 参考模型 · Reference | PMX used for the original shot. The magnifier helps find candidates |
| 角色动作 · Motion | VMD with bone and facial animation |
| 相机镜头 · Camera | VMD with camera keyframes |

1. Select **仅镜头** (Camera only) and **智能构图 · 原关键帧** to keep the original keyframe timing.
2. Use **构图巡检** to find shots that may crop the performer. Increase camera distance for a tight sequence or change the vertical offset for one shot.
3. For a jump or a quick crouch, try **逐帧补偿** (Per-frame correction). To make later edits easier, try **高级 → 智能精简** and check the cuts again.
4. In a copy of your MMD project, switch to camera mode and load `镜头.vmd`. Camera-only exports use the original motion. For a paired export, also load the new motion onto the character.

**Ctrl + S** saves an `.mmda` project containing local file references. Keep the assets with it when moving computers. Exports default to `Documents/MMD 工坊导出`. The clock icon opens export history.

## Preview at 60 or 120 fps

Open **设置 → 预览性能 → 预览帧率上限** (Settings → Preview performance → Frame rate cap). Try 60 fps first to inspect a wrist or a strand of hair during a fast turn.

| Setting | What changes |
| --- | --- |
| 15 / 24 / 30 fps | Defaults to 30. Lower caps reduce work without slowing the motion |
| 60 / 120 fps | Playback samples poses between timeline frames. Display refresh, WebView2 and system load limit actual throughput |
| Bullet 2.75 preview | Opt in under **镜头适配 → 高级**. A separate 30 / 60 / 120 Hz setting controls simulation steps |
| VMD timing | Stays at 30 fps. Pausing returns to a whole frame. Preview samples and simulated physics stay out of the exported VMD |

For smoother hair and fabric edges, set **模型抗锯齿** to hardware MSAA or MSAA with supersampling. Auto prefers hardware. Lite and skeleton modes skip antialiasing. Hover over the preview badge to see the active sampling mode.

For jittery accessories, start with 60 Hz physics and try 120 Hz if needed. The solver now keeps locked axes constrained, limits stiff spring rebound and subdivides 30 Hz steps for tiny dynamic bodies. Very light accessories can still shake.

![Preview performance with the 120 fps cap selected](docs/images/预览性能.png)

## Inside the workshop

| [Framing checks](docs/images/构图巡检.png) | [Timeline](docs/images/时间轴.png) |
| --- | --- |
| ![Framing checks](docs/images/构图巡检.png) | ![Timeline](docs/images/时间轴.png) |
| Review potential cropping by shot | Compare motion and camera keys |
| **Material groups** | **Project checks** |
| ![Material groups](docs/images/材质分组.png) | ![Project checks](docs/images/工程体检.png) |
| Organize material names and groups | Check asset references before handoff |

Explore [texture cleanup](docs/images/贴图整理.png), [track mapping](docs/images/轨道映射.png), [beat markers](docs/images/节拍标记.png) and [dynamic themes](docs/images/动态主题.png).

## What should I double-check in MMD?

Atelier previews toon shading, sphere maps, outlines, VMD lighting and self-shadowing. Shared toon textures and some deformations are approximate. Arm collision checks use simplified bones, so fingers can still clip through clothing when the counter reads zero. Play from the beginning in MMD to check wrists, hair, clothing, wings and MME effects.

<details>
<summary>Build and test from source</summary>

Extract the [Source.zip](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.1/MMDAtelier-1.2.1-Source.zip) and open Windows PowerShell at its root. The archive includes offline build dependencies.

~~~powershell
.\build\compile.ps1 -Release
.\build\runtime314\python.exe -B -I -X utf8 .\tests\regress.py
.\MMDAtelier.exe
~~~

Close the app before building the test host and running the desktop preview suite.

~~~powershell
.\build\compile.ps1
.\tests\desktop.ps1 -Test physics.js
~~~

[Build notes (Chinese)](构建说明.txt) · [Third-party licences](licences/)

</details>

For bug reports, include the version, GPU, preview settings, frame number and steps to reproduce. Hide personal paths and share only assets you have permission to publish.

## License

MMD Atelier’s original code and documentation text are available under the [MIT License](LICENSE). You may use, modify and redistribute them commercially. Keep the copyright and permission notices in copies or substantial portions. See the [scope of the licence](LICENSE-NOTICE.md) and [third-party notices](licences/第三方说明.txt) for the Lumi assets, artwork and bundled components.

Independent, unofficial project. The AI-generated [Hatsune Miku artwork](docs/promo/) is promotional. No Hatsune Miku model, MMD executable or video encoder is included.
