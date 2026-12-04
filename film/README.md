# 星际漫游 180°

可编辑工程为同目录的 `CosmicOdyssey.blend`。工程按米建模，使用 Blender 5.2 LTS、Cycles、OpenImageIO、OpenColorIO、FFmpeg 和 MKVToolNix。默认母版为每眼 4096 × 4096，左右排列，每秒 90 对独立画格。198 秒共 17,820 对。

## 打开工程

从仓库根目录运行以下命令以取得大型体积资产，再打开工程。下载器按字节范围读取 WDAS 官方压缩包，校验 ZIP CRC 和文件 SHA‑256。半分辨率云密度文件占 492 MB。其余生产资产随仓库提供。

```sh
npm run film -- assets
```

六个场景可在 Blender 场景菜单中单独打开。`elevator` 场景在 01:12 从电梯外看向高山与云谷，01:16 靠近导向环，01:20 从上方俯视轿厢、主缆与检修桥，01:24 从地表看发动机，01:27 靠近回收厂房。`rings` 场景在 01:30 交代完整的土星和环系，01:39 收近，01:48 进入 A 环冰粒之间。移动观察位置或改变太阳角度，可以检查地形、冰粒和云团的遮挡与受光。重新从制作脚本构建所有场景使用 `npm run film -- build`。

## 渲染和校验

00:37 的舱外作业按 STS‑112 实拍照片布置。航天员一只脚固定在机械臂末端，另一侧的手套握住检查设备。服装网格保留生命保障背包、面罩和原来的手套，肘膝的隔热层有实际起伏。01:25 的发动机全景把山谷低云沿东西和南北各移 750 米，右侧积云按源模拟的三个方向统一缩放。三个时刻的液态水体素分别重新核对了地形遮挡。

```sh
npm run film -- boards
npm run film -- preview --shot elevator
npm run film -- render --priority elevator
npm run film -- render --inspect-at 81 --inspect-at 85 --priority elevator
npm run film -- status
npm run film -- pack
npm run film -- verify
```

`preview` 从同一时间轴渲染每眼 640 像素、24 fps 的有声审片版。`render` 从原生时间轴逐帧输出左右眼线性半精度 EXR，经 AgX / Rec.1886 转换后合成为 10-bit HEVC。每秒编码为一个独立片段，通过校验后释放对应 EXR。重新执行同一命令会复用有效片段和完整的双眼帧。依赖变化时会建立独立缓存。只要两次构建记录里的镜头来源、输入资产和渲染参数相同，新缓存就能复用该镜头已经完成的画格。

`--start` 为包含的绝对起点，`--end` 为排除的绝对终点，均以秒计。接受分数字符串以精确指定非整数秒。成功渲染指定范围后会自动合成该范围的影片、同步音轨和章节。

`--inspect-at` 会把指定秒的双眼原生帧提前渲染到当前片段缓存，并在 `film/output/inspection` 保留可单独查看的全分辨率图。精确到单帧可用 `--inspect-frame`，帧号从零开始。例如 90 fps 母版的 01:21 当秒第二帧为 `--inspect-frame 7291`。随后全片续用已完成的画格。

`status` 可在渲染期间运行，统计当前工程版本已有多少对画格进入通过校验的视频片段，以及多少对仍存放在帧缓存中。审片版使用 `status --profile review`。同一对画格只计数一次。

00:34 到 00:40 跨越前两个场景，可以直接以时间范围生成接点样片。

```sh
npm run film -- render --start 34 --end 40
npm run film -- render --shot rings --start 116 --end 117
```

成片位于 `film/output`。默认空间音轨是 48 kHz、10 声道的 FB360 TBE 8.2 Opus。第二条为 AAC 立体声。Matroska 包含左右眼顺序、180° 裁切投影和中文章节。`verify` 会逐帧解码，复查双眼、尺寸、显示时间戳和每条音轨的实际解码长度，并留下同名的 `.frames.json`。198 秒完整混音每声道包含 9,504,000 个采样。影像可另用 `--profile 6k90`、`8k60` 或 `6k60` 从场景重渲。60 fps 按各自的实际显示时间取样。

逐帧检查同时读取六块 128 × 128 的原像素区域，每眼三块。报告记录各区域的细节变化，以及每幕变化最大的帧号，便于回到原始双眼画格排查闪烁、遮挡和材质跳变。整幅图的曝光与黑帧另行统计。

Windows 默认从标准安装目录找到 Blender，并在本地缓存经校验的 MKVToolNix 104。渲染主机需要支持 8K HEVC Main10 的 NVIDIA 编码器。其他安装位置可设置 `VR_BLENDER`、`VR_FFMPEG`、`VR_FFPROBE`、`VR_MKVMERGE`，或同时设置 `VR_BLENDER_PYTHON` 和 `VR_OCIO_CONFIG`。`--cache` 可以指定片段和中间帧所在的磁盘。

在这台 NVIDIA 工作站并行使用 CPU 时，可为该任务设置 `VR_BLENDER_DEVICE=CPU` 和 `VR_BLENDER_THREADS`。Blender 单独使用 CPU 渲染，随后 FFmpeg 仍可访问显卡上的 HEVC 编码器。

## 地形和体积的复核

`film/inspect_sets.py` 在 01:21 渲染原视角、平移约 452 米的视角、独立地表、独立体积、发动机近景和面向远山的机位，再渲染 01:25 的地表正片机位。脚本导出相机坐标、网格面数和实际加载的 VDB 网格名称。运行时把输出目录作为最后一个参数。

```sh
blender -b film/CosmicOdyssey.blend --python-exit-code 3 -P film/inspect_sets.py -- film/output/physical-check
blender -b film/CosmicOdyssey.blend --python-exit-code 3 -P film/inspect_sets.py -- film/output/physical-check shadows
blender -b film/CosmicOdyssey.blend --python-exit-code 3 -P film/inspect_sets.py -- film/output/physical-check editorial
blender -b film/CosmicOdyssey.blend --python-exit-code 3 -P film/inspect_sets.py -- film/output/valley-check landscape
blender -b film/CosmicOdyssey.blend --python-exit-code 3 -P film/inspect_sets.py -- film/output/valley-check landscape-motion
```

`shadows` 将机位固定在厂区上方，对相机隐藏云团本身。它先保留云层对光线的作用，再关闭云层，输出可对齐查看的两幅地面图与亮度差统计。

下列命令可复测 01:13 一团云投在真实山坡上的阴影。脚本从工程载入日光、大气、地形和云密度，在同一机位各拍一次保留和移除云团的地面。测量使用线性 EXR，PNG 供观看。`sunlit` 沿光线找到有直射阳光的坡面，`apron` 取厂区旁云团下方的接收面。输出记录受光面朝向、山脊对太阳的遮挡距离，以及各个小区块在线性光下的衰减。

```sh
blender -b -t 3 --python-exit-code 3 -P film/measurements/cloud_shadow.py -- film/CosmicOdyssey.blend film/output/cloud-shadow/sunlit sunlit
blender -b -t 3 --python-exit-code 3 -P film/measurements/cloud_shadow.py -- film/CosmicOdyssey.blend film/output/cloud-shadow/apron apron
```

两个主导向环各有十六组可拆卸折边盖板。每个环上的六处伸缩铰设有检修开口，从上方可以看见叉座和横销。工程校验会沿全部 128 个盖板螺栓向下发射射线，检查螺栓是否确实压进板面。

`regional_horizon.py` 在已保存的工程内临时换回原区域网格，随后恢复细化远山。两次曝光均使用 01:13 的眼位、相同的日照和参与散射的大气，记录每条测量射线的地表距离、山脊天际线和一对可并排比较的 PNG。`valley_cloud.py` 将谷内液态水体积单独放在测光光路中，比较三个时刻的实际透光率与源网格的垂直积分。它们都在 Blender 后台运行。

```sh
blender -b -t 3 --python-exit-code 3 -P film/measurements/regional_horizon.py -- film/CosmicOdyssey.blend film/output/regional-horizon
blender -b -t 3 --python-exit-code 3 -P film/measurements/valley_cloud.py -- film/CosmicOdyssey.blend film/output/valley-cloud
```

`landscape` 冻结 01:13 的风和轿厢，把摄影机平移约 452 米。它导出两个视点、单独的地表和单独的天气，并按距离统计两处机位都能看见的地形采样点在画面上移动了多少像素。随后固定机位，量取 01:12 至 01:14 之间各个三维云团移动的米数，以及可见云团在画面中的位移。

`landscape-motion` 沿同一基线移动桌面检查摄影机，从 48 个位置独立渲染两秒影片。可直接打开输出目录内的 `valley-camera-travel.mp4`，观看近处钢索移出视野时山体与云层之间的遮挡。随附的 JSON 记录每次曝光时的相机坐标。

`editorial` 从正式摄影机的位置输出 01:13 的山谷、01:21 的轿厢、01:25 的发动机全景及 01:28 的四联进气口。这里使用直线透视，便于在普通屏幕上逐张对照。需要检查头显视野和双眼原始像素时，使用上面的 `render --inspect-at` 命令。渲染前的几何检查还会量取两级地形的接缝、读取云密度网格和土星环体积，并把结果写入 `film/output/checks/geometry.json`。

`editorial` 还会输出 `88-framing.json`。它把四个真实转轴投影到和 MOREVFX 09:18 参考帧相同的裁切视野，逐个记录它们与人工标记中心的像素距离。原始画幅、裁切范围及四处标记保存在 `measurements/engine-intakes-reference.json`，方便复测。光照、材质和蒸汽的差异另用渲染画面检查。

航天服、电梯、发动机与土星环可直接检查双眼原像素。把下面的 `<版本目录>` 换成 `--inspect-at` 生成的目录名。脚本从每只眼各取四块 448 × 448 原像素，另存普通屏幕可看的左右视图、源文件哈希和每块在原帧中的坐标。同一机位内的裁切位置固定，便于对照用 `--inspect-frame` 留下的相邻画格。

```sh
blender -b --python-exit-code 3 -P film/measurements/native_crops.py -- "film/output/inspection/<版本目录>/elevator-007920.png"
```

土星环的颜色参照卡西尼照片，透光程度另用航海家二号的恒星掩星数据校准。以下命令从保存的工程取出七米厚的环带，用白色背光分别从垂直和高出环面 30° 的方向照相。输出包括四张线性 EXR、各环的平均直达光透过率，以及恩克环缝在 88% 透过率处的两个边界。测量位置避开近景独立冰块，便于和远距离掩星记录比较。

```sh
blender -b -t 3 --python-exit-code 3 -P film/measurements/ring_transmission.py -- film/CosmicOdyssey.blend film/output/ring-transmission
```

高程预处理使用 Blender 配套的 Python 运行 `film/terrain.py` 和 `film/orbital_earth.py`。近区 84 × 84 公里采用区域测绘数据，边界逐点接到含地球曲率的 430 公里远山。区域网格取自 116 块高程数据。01:13 视野内的近处岩脊另取 Haute-Savoie 激光雷达数据，在约 2.9 × 2.9 公里的范围采用四米采样。远山北向约 44 至 89 公里的区域缝入三块 Copernicus GLO-30 测绘数据，沿北向间隔约 100 米，横向约 44 至 89 米。坡度、迎风坡和地形凹陷决定积雪与裸露岩层的位置。厂区道路沿地表三角网铺设。六座回收厂房各有一处屋顶排汽口和两处地面泄压口。地面蒸汽从有通孔的扩散管排向厂前空地，壳肩上的回流管和格栅检修桥会投射自身的阴影。远处云团随风移动。近处山谷云场采用 25 米分辨率的 UCLA‑LES 三维模拟，按 10 秒间隔读取三个液态水场，在正片时间轴上逐帧混合。水滴消光和米氏散射共用 10 微米的有效半径。区域空气密度随海拔衰减，喷流在独立体积中随时间流动。轨道镜头使用全球地形网格和厚 76 公里的大气壳。舱外服为 NASA 三维模型。参照图、扫描材质、数据来源和授权见 [资产说明](assets/CREDITS.md)。

站外作业镜头用 STS-112 照片的 161 个地球边缘采样点校准了地球方位。保持原有轨道距离后，等效观察高度为 420.7 公里，参考照片中的边缘均方根误差为 14.94 像素。画面内的地球仍由实测地表、海洋和 76 公里高的大气壳组成。海面上空的三维云柱随视线积分，日照同时照亮航天服、机械臂和云。参考照片见 [NASA · STS-112 Spacewalk](https://www.nasa.gov/image-article/sts-112-spacewalk-2/)。

用 CPU 渲染黑洞段的 8K90 母版时，程序逐条读取光线的吸积盘辐射量。该值为零的光线直接取对应方向的背景星光，盘面贡献大于零的光线照常计算湍流和亮度。02:21 的左右眼分别与原积分结果逐像素比较，共检查 33,554,432 个像素，半精度线性 RGB 差异为零。渲染器会核对工程、积分代码和两张光线传播数据表的版本。[逐眼校验记录](measurements/horizon-integration.json)
