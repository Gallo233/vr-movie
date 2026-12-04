# 星际漫游 180°

这部 3 分 18 秒的立体影片从地球轨道上的空间站出发，沿太空电梯俯视云海中的行星发动机，随后穿过土星环，抵达黑洞与黑石。离线母版采用 VR180 左右眼排列，每眼 4096 × 4096，原生 90 fps。

## 黑洞段《视界边缘》

这一章覆盖全片 2 分 06 秒至 2 分 42 秒。36 秒母版包含 3,240 对独立渲染的双眼画面，采用 8192 × 4096、90 fps、10-bit HEVC 编码，并附有空间声和立体声两条音轨。[下载 VR180 母版](https://github.com/Gallo233/vr-movie/releases/download/horizon-vr180-8k90-v1/CosmicOdyssey_Horizon_8K90_VR180.mkv) · [查看逐帧和音频校验报告](https://github.com/Gallo233/vr-movie/releases/download/horizon-vr180-8k90-v1/CosmicOdyssey_Horizon_8K90_VR180.frames.json)

## 打开影片工程

在仓库根目录运行以下命令，取得工程需要的大型体积云文件，然后用 Blender 5.2 LTS 打开 [CosmicOdyssey.blend](film/CosmicOdyssey.blend)。

```sh
npm run film -- assets
```

时间轴、分段渲染、空间音轨和双眼校验见[制作说明](film/README.md)。分镜与验收标准见[制作计划](PLAN.md)，测绘数据、天文观测和摄影参考见[素材来源](film/assets/CREDITS.md)。

原始实时 WebXR 版本保留在 `src/`，可通过 `npm install` 和 `npm run dev` 启动，供构图和镜头调度对照。
