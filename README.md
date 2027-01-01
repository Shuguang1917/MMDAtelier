<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>

![MMD 工坊 · MMD Atelier，初音未来主题宣传插画](docs/promo/hero.png)

# MMD 工坊

**给新角色换上原来的镜头。** 换了身高或头身比不同的 PMX 模型，原本的面部特写可能只剩半张脸。MMD 工坊能根据参考角色和动作调整相机位置与距离，让你在同一帧对比构图，再导出可继续编辑的镜头 VMD。

**[下载 Windows x64 便携版](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/MMDAtelier-1.2.0-Win64.zip)** · [v1.2.0 发布说明](https://github.com/Shuguang1917/MMDAtelier/releases/tag/v1.2.0) · [SHA-256](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/SHA256.txt) · [反馈问题](https://github.com/Shuguang1917/MMDAtelier/issues)

适用于 Windows 10 / 11 x64，界面为简体中文。需要 .NET Framework 4.8 和 Microsoft Edge WebView2 Runtime。完整解压后运行 `MMDAtelier.exe`，保留旁边的目录和 DLL。无需单独安装 Python。当前程序未做代码签名。

## 先看第 92 帧

打开内置的 **Lumi 示例工程**，按空格播放或暂停，输入帧号 `92`，点「对比」，左右拖动分隔线。左侧是原镜头，右侧是适配后的镜头。观察眼睛的位置和头顶留白，就能看出同一动作在两种构图里的差别。

[查看第 92 帧的实机分屏截图](docs/images/分屏对比.png)

## 换成自己的角色

1. **导入素材。** 按 `Ctrl + I`，将新角色放进「目标模型」，将制作原镜头时使用的角色放进「参考模型」。分别指定角色动作 VMD 和相机镜头 VMD。不确定参考角色时，可点放大镜查找候选模型并核对。
2. **先保留原关键帧。** 选择「仅镜头」和「智能构图 · 原关键帧」。用「构图巡检」找到需要复查的分镜。整段太近就调镜头距离，只有某段偏高则单独调该段的垂直偏移。
3. **选择合适的精度。** 快速下蹲或跳跃时，如果关键帧之间仍会出画，试用「逐帧补偿」。后续还要手调时，在「高级」里尝试「智能精简」，对比后再导出。
4. **回到 MMD 复查。** 点击「导出镜头 VMD」，在 MMD 工程副本的相机模式载入 `镜头.vmd`。仅导出镜头时沿用原动作，联动导出时请同时载入配套的新动作。

按 `Ctrl + S` 保存 `.mmda` 工程。它引用本机路径，不会打包素材。默认导出目录为「文档 / MMD 工坊导出」，点顶栏时钟可以找到历史记录。

> 工坊用简化骨骼和投影估计构图及碰撞。请在 MMD 里复查衣发、翅膀、道具、物理和 MME 效果。程序不含 MMD 本体或视频编码器。

## 同一个工程里的其他工具

| ![初音未来取景宣传插画](docs/promo/camera.png) | ![初音未来配色宣传插画](docs/promo/palette.png) |
| --- | --- |
| **镜头与动作** · 在[时间轴](docs/images/时间轴.png)上定位切镜，用[构图巡检](docs/images/构图巡检.png)回看问题帧，或为多个角色批量适配。 | **材质与配色** · [翻译和分组材质](docs/images/材质分组.png)，[整理贴图](docs/images/贴图整理.png)。Monet 可从模型提取界面配色，也可以锁定喜欢的颜色。 |

- **导入后** · 用[轨道映射](docs/images/轨道映射.png)核对名称，用[工程体检](docs/images/工程体检.png)排查素材问题。
- **调整节奏** · 通过[节拍标记](docs/images/节拍标记.png)对照音乐和动作。
- **预览卡顿** · 点击预览右下角的[性能档位](docs/images/预览性能.png)，选择「流畅」或「骨架」，也可限制为 15 或 24 fps。显示上限不会改变导出的 VMD。「骨架」只显示关节和取景，检查衣物前请切回网格预览并等待贴图加载完毕。

## 文档与构建

## 1.2.0 的预览与导出

- **设置 → 预览性能** 可切换 MMD 风格光照与自阴影。支持 PMX 色阶、球面贴图和描边，跟随 VMD 灯光颜色、方向与自阴影开关。流畅档省略描边和自阴影。
- **镜头适配 → 高级 → 物理预览** 可启用 Bullet 2.75。默认关闭。建议先用 60 Hz、预热 6 帧、重力 9.8。打开「对比」看适配后头发和衣摆的变化。模拟结果只用于预览，导出后由 MMD 重新计算。
- **仅动作 / 联动导出** 会检查上臂和前臂扭转骨的固定轴冲突。符合条件时逐帧转移旋转，保留手指轨道。请在 MMD 复查贴脸、抱臂等姿势。

按 `F1` 打开图文说明，或解压后在浏览器中打开[使用说明.html](docs/使用说明.html)。另见 [实测结果与限制](docs/实测报告.txt)和[离线源码包](https://github.com/Shuguang1917/MMDAtelier/releases/download/v1.2.0/MMDAtelier-1.2.0-Source.zip)。

<details>
<summary>从源码编译、运行测试与配置模型库</summary>

在仓库根目录打开 Windows PowerShell，使用随附的离线依赖。

~~~powershell
.\build\compile.ps1 -Release
.\build\runtime314\python.exe -B -I -X utf8 .\tests\regress.py
.\MMDAtelier.exe
~~~

参考模型库默认为 `Documents\MMDAtelier\Models`，也会搜索 `Documents\MMDfit\参考模型`。可通过环境变量 `MMD_ATELIER_MODEL_DIR` 指定自己的目录。更多测试方法见[构建说明](构建说明.txt)。

</details>

[报告问题](https://github.com/Shuguang1917/MMDAtelier/issues/new)时请附版本、预览档位、出错帧号及复现步骤。截图请遮住本机路径，避免上传私人工程和未经许可的素材。

[初音未来主题插画](docs/promo/)由 AI 生成，仅用于宣传。工坊为独立非官方项目，未附带初音未来模型。第三方组件的来源与许可见 [licences](licences/)。
