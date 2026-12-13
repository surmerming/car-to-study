# 小小车展 car-to-study

给小朋友看的一场"车类型车展"：**40 种车的真实图鉴**（按车族分类，每张都有配音）+ **three.js 3D 展台**（18 台程序化建模的车，7 个机位）+ **福宝杯卡丁车赛**（同一条 3D 环道，选任意车型跑 3 圈）。

单文件静态站：`index.html` 里包含全部 HTML / CSS / JS，three.js 从 jsDelivr 通过 importmap 加载，不需要打包构建。

## 快速开始

```bash
pnpm install   # 没有依赖，跳过也行
pnpm dev       # 起本地服务 → http://127.0.0.1:5173/
```

换端口 / 换监听地址：

```bash
pnpm dev -- --port 8080 --host 0.0.0.0
```

## 常用命令

| 命令 | 作用 |
|---|---|
| `pnpm dev` | 启动本地静态服务（默认 5173），支持 Range，音频可拖动进度 |
| `pnpm preview` | 同一个服务，换到 4173，模拟"预览" |
| `pnpm build` | 生成发布目录 `dist/`（`index.html` + `race.html` + `assets/models` + `assets/audio`） |
| `pnpm check` | 语法自检两个脚本 |

`pnpm dev` 背后是 `scripts/serve.mjs`，零依赖、纯 Node，不装任何包也能跑（Node ≥ 20）。

## 目录

```
index.html              单文件站点（3D 展台 + 真实图鉴 + 配音逻辑）
race.html               福宝杯卡丁车赛（选车 + 环道 + 驾驶物理 + AI + 结算）
assets/models/*.glb     18 台可开上赛道的车模
assets/audio/*.mp3      40 段图鉴配音 + 主展区配音（相对路径引用）
assets/audio/siren/*.mp3 警车/消防车/救护车的警笛（讲解前先播，CC0 / CC BY-SA 4.0）
assets/*.jpg            图鉴原图本地备份（网页实际走平台 CDN，不依赖它）
scripts/serve.mjs       本地静态服务器
scripts/pack.mjs        打包 dist/，供 lark-cli 整包发布
scripts/narrate.py      用本地 Qwen3-TTS 重新生成配音（可选）
车展策划与三维展示文档.md  分类谱系、图鉴清单、机位设计、带看脚本
```

## 🏁 赛车模式 race.html

一条 500 米的"彩虹环道"：立体起伏、沙色路肩、蓝白连续护栏、白色车道虚线与弯道箭头牌、起跑拱门与信号灯、看台、气球、4 条蓝色加力带，两侧是起伏的绿色草坡和树林。18 台车任选，统一缩放到 5 米，按车型给出不同的速度 / 加速 / 操控 / 重量，和 3 台 AI 同场跑 3 圈。

```bash
pnpm dev
# 浏览器打开 http://127.0.0.1:5173/race.html
# 车展首页右上角也有「🏁 卡丁车赛」入口
```

| 操作 | 作用 |
|---|---|
| ↑ / W | 油门 |
| ↓ / S | 刹车、倒车 |
| ← → / A D | 转向 |
| Shift | 氮气（蓝色能量条，压加力带会补满） |
| R | 回到赛道中央 |
| C | 切换近 / 远 / 车尾镜头 |
| Esc / P | 暂停 |

其他：手机上会自动出现方向键和 N₂O 按钮；`?auto=1` 是验收用的自动驾驶模式，可以自动跑完 3 圈检查圈数与结算。

## 链接参数

| 参数 | 含义 |
|---|---|
| `?still=1` | 关掉自动旋转 |
| `?car=N` | 直接打开第 N 台 3D 车（0–15） |
| `?view=hero\|side\|front\|rear\|plan\|low\|top` | 指定机位 |
| `?gal=1` | 直接打开真实图鉴 |
| `?gal=1&galcat=工程机械` | 打开图鉴并筛到某一类 |
| `?gal=1&open=N` | 直接打开第 N 张图鉴详情（0–39） |

## 发布

音频路径是 JS 动态拼的，`--file-path` 的引用扫描收不到，必须整包发：

```bash
pnpm build
lark-cli apps +deploy --dir ./dist --app-id app_17ku6fx97h1
```

发布后验证音频真的通了：

```bash
curl -sL -o /dev/null -w "%{http_code}\n" \
  https://4mqe3waja0fkg.doubao.link/app/app_17ku6fx97h1/assets/audio/pump.mp3
```