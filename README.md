# KB-Campus · 大连理工大学开发区校区

用 Blender 和 Python 搭建的一座校园。可以在学苑桥上往西看两座湖，也可以沿教学楼前的路走到球场，或者把镜头拉到憩苑，看看宿舍之间的小路和花园。

[视频预览](#视频预览) · [下载 R12.0 可编辑工程](https://github.com/KlldYKG/DLUT-Development-Campus-3D/releases/download/v12.0/KB-Campus.blend) · [查看更新和校验文件](https://github.com/KlldYKG/DLUT-Development-Campus-3D/releases/tag/v12.0) · [R11 五组同机位对比](docs/comparison.jpg) · [参考项目分析与落实清单](docs/Comparison.md)

![开发区校区鸟瞰](docs/campus.jpg)

## 写在前面

这个项目并不完美，有许多地方还需要优化。本人经验有限，希望大家一起努力，让这个模型更接近我们熟悉的校园。

如果你发现某条路实际走不通、哪栋楼的门开错了方向，或者想补充自己常走的一条小径，欢迎[提交 Issue](https://github.com/KlldYKG/DLUT-Development-Campus-3D/issues)。写明地点、朝向和大致时间就很有帮助。也欢迎提交修改，附上相同机位的前后截图，方便大家核对。

这是个人制作的非官方校园模型。建筑高度、门窗、局部高差、植物和小路包含推定，场景适合浏览与创作。部分建筑只有外观。需要出行或工程尺寸时，请以学校指引及现场情况为准。

## 视频预览

[下载完整介绍片（MP4，1080p30，62.60 秒，约 127.7 MB）](https://github.com/KlldYKG/DLUT-Development-Campus-3D/releases/download/v12.0/KB-Campus_Intro.mp4)

[![R12 校园介绍片静音预览，依次展示 13 个镜头和片尾](docs/R12-preview.webp)](https://github.com/KlldYKG/DLUT-Development-Campus-3D/releases/download/v12.0/KB-Campus_Intro.mp4)

上方动图从每个镜头各选取一秒。完整版含中文字幕与配乐，点击预览图即可下载。

配乐为 Kevin MacLeod 的《Carefree》（incompetech.com），采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 授权。影片节选了原曲并调整响度和淡入淡出。

## 直接打开

下载上方的 **KB-Campus.blend**，用 Blender 4.5 LTS 打开。按小键盘 0 查看相机，拖动时间轴可切换 13 个镜头。场景使用 Cycles，设置为 1920 × 1080、30 fps，共 1,758 帧。天空图已打包，文字已转网格。工程约 184.1 MB。下载完成后，可用 [SHA-256 校验清单](https://github.com/KlldYKG/DLUT-Development-Campus-3D/releases/download/v12.0/SHA256SUMS.txt) 核对工程、MP4、镜头表和对比图。在 PowerShell 中运行 `Get-FileHash .\KB-Campus.blend` 即可查看工程摘要。

## R12.0 Final 更新

- **憩苑生活区**重新布置七舍折角主楼与活动裙房，调整一至六舍门厅、食堂坡道和楼间通道。南北门新增分流设施与取餐区，部分位置为推定。
- **学苑桥与路网**调整桥上横梁、罩棚及两端接坡，补齐东北外围道路，修复局部地形遮挡并移开占道植被。
- **影片**重新渲染全部 13 镜，轻微提亮暗部并加入暖色，沿用原字幕、配乐与片尾。[查看逐镜记录和建模边界](docs/R12.md) · [原图与调色对比](docs/R12-grade.jpg)

## R11 历史对照

| 位置 | 修改 | 同机位对照，左旧右新 |
|---|---|---|
| 篮球场西侧 | 南、中、北三处入口接上人行道，北口补台阶、平台及扶手 | [北口](docs/north.jpg) · [中口](docs/middle.jpg) |
| 篮球场内外 | 16 副篮架补齐支撑和空心篮圈，围网外增加花境和坐凳 | [篮架](docs/basket.jpg) |
| 学苑桥 | 西侧台阶顺着桥面落到园路，东侧平接食堂平台 | [西口](docs/west.jpg) · [东口](docs/east.jpg) |

![球场北口前后](docs/north.jpg)

## 从源码重建

下载 [v12.0 源码 ZIP](https://github.com/KlldYKG/DLUT-Development-Campus-3D/archive/refs/tags/v12.0.zip)，解压后在含有 README.md 的目录打开 PowerShell。以下命令已在 Windows、Blender 4.5.17 LTS、Python 3.14 下测试。先确认 `blender --version` 和 `py --version` 能运行。

首次运行会从 AWS 下载 28 张地形瓦片，存入 `ref/dem`。若下载中断，再次运行地形脚本即可使用已下载的瓦片。默认优先使用本机中文字体，缺少字体时会提示并跳过对应标牌。需要指定字体时，在构建前设置 `$env:KB_FONT` 为可用的中文字体文件绝对路径。更换字体会影响文字网格。

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy pillow
.\.venv\Scripts\python.exe tools/prepare_dem.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
$env:KB_BUILD = "$PWD/build/candidates/R12-local"
blender -b --factory-startup --python-exit-code 1 -P src/build_scene.py -- --out-dir "$env:KB_BUILD"
blender -b "$env:KB_BUILD/KB-Campus.blend" --python-exit-code 1 -P src/validate.py
blender -b "$env:KB_BUILD/KB-Campus.blend" --python-exit-code 1 -P tools/check_access.py -- "$env:KB_BUILD/access.json"
blender -b "$env:KB_BUILD/KB-Campus.blend" --python-exit-code 1 -P tools/ground_cover_scan.py -- "$env:KB_BUILD/ground-cover.json"
py tools/compare_meshes.py "$env:KB_BUILD/validate.json"
```

成功后在 `build/candidates/R12-local` 打开 `KB-Campus.blend`。检查 `validate.json` 中的 `errors` 应为空列表。可将 `mesh_hashes` 与[发布基线](docs/validate.json)的 376 个网格指纹比较。不同目录重建的工程文件可能包含不同的路径信息，完整文件校验值用于核对原始下载。

如需快速试渲教学楼与球场，在同一 PowerShell 窗口运行以下命令。没有可用的 GPU 时脚本会回退至 CPU，也可提前设置 `$env:KB_DEVICE = "CPU"`。

```powershell
blender -b "$env:KB_BUILD/KB-Campus.blend" --python-exit-code 1 -P src/render.py -- --frames 1012 --samples 2 --scale 35 --out "$env:KB_BUILD/test-render"
```

重复构建时请为 `KB_BUILD` 选择新目录，避免覆盖先前的工程。工程时间轴为 58.60 秒，成片另加 4 秒片尾。字幕、配乐和片尾在渲染完成后合成。生成动画时请使用同一次构建的全部帧。

## 怎样继续改

- [全校空间调整](src/kb_campus_fit.py) 和 [外围道路](src/kb_reference13.py) 在场景构建中分阶段执行。憩苑增量修改见 [第一个模块](src/kb_living15.py) 至 [取餐区模块](src/kb_living21.py)，调用顺序见建模入口。

- [建模入口](src/build_scene.py) 依次生成地形、水体、道路、建筑、景观和相机。[道路参数](config/roads.json) 管理部分连接段。
- [球场和桥头](src/kb_final_access.py) 集中定义入口、阶梯、篮架、坐凳与花境。[场地与桥](src/kb_plazas.py) 提供桥轴和场地标高。[地面检查](src/kb_ground_cover.py) 处理绿地与硬质场地的交叠。
- [固定相机](tools/review_final.py) 用于复拍。[通行采样](docs/access.json) 记录 5 条路线的 538 个落脚面与上方净空检测。[地面扫描](docs/ground-cover.json) 在本次检测范围内未检出草地遮挡。门位、北侧高差和无障碍绕行仍需现场核对。

## 资料与致谢

- 建筑、道路与水体底图来自 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。整理后的 [地理数据](build/geo.json) 按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。
- 高程取自 Mapzen Terrain Tiles 的 Terrarium 数据，经局部整平与采样。地形数据提供方包括 NASA、USGS 等，详见[数据来源与署名](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)。天空由 [Python 脚本](src/make_sky.py) 生成。
- 感谢 [DUT-Modeling](https://github.com/ruihong1109-ctrl/DUT-Modeling) 对分模块建模和镜头组织的启发。另两份开发区校区作品给了我关于入口、园路和桥头分流的启发，[对照记录](docs/Comparison.md) 列出了具体版本和差异。
- 早期建模还参考了学校公开资料、校园导览图、Bing Maps 与高德地图影像。发布包采用自行生成的几何、材质和渲染图。
