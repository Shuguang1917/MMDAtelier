<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong></p>

![MMD Atelier promotional illustration featuring Hatsune Miku](docs/promo/hero.png)

# MMD Atelier

**Keep the framing when you switch characters.** A close-up that worked for one PMX model can cut off another character’s face. MMD Atelier adjusts camera position and distance using a reference model and motion. Compare the two shots at the same frame, then export an editable camera VMD for MikuMikuDance.

**[Download for Windows x64](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/MMDAtelier-1.2.0-Win64.zip)** · [v1.2.0 release](https://github.com/Shuguang1917/MMDAtelier/releases/tag/v1.2.0) · [SHA-256](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/SHA256.txt) · [Report an issue](https://github.com/Shuguang1917/MMDAtelier/issues)

Windows 10 or 11 x64, .NET Framework 4.8 and Microsoft Edge WebView2 Runtime are required. Extract the entire ZIP and run `MMDAtelier.exe`. Keep the folders and DLLs alongside it. Python is bundled. The executable is unsigned. **The app interface is in Simplified Chinese**, so this guide includes the labels you will see.

## Try frame 92

Open the bundled Lumi project. Press Space to play or pause, go to frame `92`, select **对比** (Compare) and drag the divider. Look at the eyes and the space above the head. The original camera is on the left and the adjusted camera is on the right.

[See the in-app comparison at frame 92](docs/images/分屏对比.png)

## Fit a camera to your own character

1. **Import** with `Ctrl + I`. Set **目标模型** to the new PMX and **参考模型** to the PMX the camera was designed for. Load the character motion and camera VMD files into their separate slots. If you are unsure about the reference, use the magnifying glass to review candidates.
2. **Start with the original keys.** Choose **仅镜头** (Camera only) and **智能构图 · 原关键帧** (Smart framing at original keys). Use **构图巡检** to locate shots that need attention. Change distance for a sequence that is too tight, or adjust vertical offset for a single shot.
3. **Review fast motion.** If the character leaves the frame during a jump between keys, try **逐帧补偿** (Per-frame correction). For fewer keys to edit later, compare the result with **智能精简** (Key reduction) under **高级** (Advanced).
4. **Export** with **导出镜头 VMD**. In a copy of your MMD project, load `镜头.vmd` in camera mode. Keep the original character motion for camera-only exports. For **联动导出** (Paired export), load the new motion too.

Press `Ctrl + S` to save an `.mmda` project. It references local files by path. Keep those assets in place. Look in `Documents\MMD 工坊导出` for exports or click the clock in the toolbar.

> Framing and collision checks use simplified bones and projections. Review hair, clothing, wings, props, physics and MME effects in MMD. The package does not include MMD or a video encoder.

## More tools in the same project

| ![Hatsune Miku with a camera](docs/promo/camera.png) | ![Hatsune Miku with color swatches](docs/promo/palette.png) |
| --- | --- |
| **Camera and motion** · Locate cuts on the [timeline](docs/images/时间轴.png), check flagged frames in the [shot review](docs/images/构图巡检.png), or fit a camera to several models in a batch. | **Materials and color** · [Translate and group materials](docs/images/材质分组.png) and [organize textures](docs/images/贴图整理.png). Monet can pick interface colors from the model or keep a palette you choose. |

- **After import** · Review [track names](docs/images/轨道映射.png) and run a [project check](docs/images/工程体检.png) for asset issues.
- **Timing** · Compare motion against [beat markers](docs/images/节拍标记.png).
- **Slower hardware** · Click the [preview quality control](docs/images/预览性能.png) in the lower right. Try **流畅** (Performance) or **骨架** (Skeleton). A 15 or 24 fps display cap leaves exported VMD timing unchanged. Switch back to a mesh view and let textures load before checking clothing.

## Documentation and builds

## Preview and export in 1.2.0

- Open **设置 → 预览性能** for MMD-style lighting and self-shadow controls. The viewport reads PMX toon ramps, sphere maps and outlines, plus VMD light colors, directions and shadow switches. Lite skips outlines and self-shadows.
- Choose **镜头适配 → 高级 → 物理预览** for the optional Bullet 2.75 preview. Start at 60 Hz with six warm-up frames and gravity 9.8. Use Compare to inspect hair and accessories on the adjusted side. MMD simulates physics again at playback. The preview adds no physics keys to exports.
- Motion and paired exports detect incompatible fixed axes on upper-arm and forearm twist bones. Eligible chains are baked per frame while retaining finger tracks. Review contact poses in MMD.

Press `F1` or open the [illustrated Chinese manual](docs/使用说明.html) locally after extraction. See also the [test report](docs/实测报告.txt) and [offline source bundle](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/MMDAtelier-1.2.0-Source.zip).

<details>
<summary>Build, test and configure the model library</summary>

Run these commands in Windows PowerShell at the repository root using the bundled dependencies.

~~~powershell
.\build\compile.ps1 -Release
.\build\runtime314\python.exe -B -I -X utf8 .\tests\regress.py
.\MMDAtelier.exe
~~~

Set `MMD_ATELIER_MODEL_DIR` to override the default reference library at `Documents\MMDAtelier\Models`. The app also checks `Documents\MMDfit\参考模型`. See [build notes](构建说明.txt) for desktop tests.

</details>

When [filing an issue](https://github.com/Shuguang1917/MMDAtelier/issues/new), include the version, preview quality, frame number and reproduction steps. Hide local paths in screenshots and omit private projects or assets you cannot redistribute.

The [Hatsune Miku illustrations](docs/promo/) are AI-generated promotional art. This independent, unofficial project does not include a Hatsune Miku model. See [third-party notices](licences/).
