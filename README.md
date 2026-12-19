# 央视与卫视 M3U 每日筛选

这个项目每天从公开播放列表收集候选，实测直播清单和视频分辨率，再生成 Apple TV 等播放器可订阅的 `CCTV-Satellite-HD.m3u`。GitHub Actions 每天北京时间 05:23 和 17:41 自动执行筛选，GitHub Pages 提供播放器订阅地址。

## 每天怎么筛

| 步骤 | 执行规则 |
| --- | --- |
| 收集候选 | 先读上一版播放列表、`regional.m3u`、本地 `extra.m3u`、可选的 `seed.m3u`、`overseas.m3u` 和 `international.m3u`，再并发拉取脚本中列出的公开上游。每个上游限 2 MiB，单个上游失败时记录日志并继续。 |
| 统一频道名 | 以脚本里的频道表为准。例如 `CCTV5PLUS` 归为 `CCTV-5+`，`上海卫视` 归为 `东方卫视`，`福建东南卫视` 归为 `东南卫视`。同一频道的不同画质合在一起比较。`CCTV-4`、`CCTV-4K` 和 `CCTV-5+` 各有独立条目。 |
| 过滤地址 | 只探测能解析到公网 IPv4 的 HTTP(S) 地址。排除明显的录播扩展名、含临时凭据参数的地址、组播及私网地址。按来源主机轮流取候选；核心央视与卫视单频道最多尝试 30 路（约 95 秒预算），其余频道最多尝试 22 路（约 75 秒预算）。 |
| 检查直播 | 读取 HLS 清单，检查直播分片并排除有结束标记或标为 VOD 的清单。遇到多码率清单，选择声明分辨率最高的变体进行探测。最后用 FFprobe 读取实际的视频编码和画面尺寸。 |
| 选择画质 | 接受 H.264 或 HEVC。达到 `3840×2160` 标为 4K，达到 `1440×1080` 标为 1080P，达到 `960×720` 标为 720P。每档同时要求宽、高达标。**央视频道与省级卫视严格要求 1080P 及以上；其余全部频道（地方台与境外频道）优先 4K/1080P，同时接受 720P 兜底**。同档优先探测耗时较短的地址。拿到 4K 就结束。普通频道拿到 4 秒内探测成功的 1080P 也可结束，重点频道会继续找 4K。 |
| 生成 M3U | **央视频道与省级卫视每台保留 2 路（主链 + 备用链）**，按画质更高、连接更快排序输出（优先取不同源站主机以防单点同时失效），且去掉显示名中的画质后缀，使两条记录保持完全相同的 `tvg-id`、`tvg-name`、`group-title` 与频道名，便于支持同名合并的 IPTV 播放器在频道页仅显示单个入口并在播放时切换备用线路。其余分组每台保留 1 路。若不同标签解析到同一个变体地址，只保留顺序靠前的频道。 |
| 发布或保留上一版 | 先完整写入临时文件，再原子替换。按**唯一频道数**统计覆盖率：零合格源、核心央视与卫视不足 35 台或新版本总频道数下降超过 `max(3, 上一版频道数 // 4)` 时保留旧文件。小幅波动时，某台没有合格源就会从当日清单省略，日志列出缺项及核心双链统计。 |

香港、台湾、新加坡、马来西亚和日本的候选地址收录在 `config/overseas.m3u` 和 `config/international.m3u`。部分频道会按地区限制播出，实际能否播放取决于播放器所用的网络。节目表和直播入口可在 [香港电台](https://www.rthk.hk/tv)、[民视新闻网](https://www.ftvnews.com.tw/Live_list.aspx)、[TaiwanPlus](https://www.taiwanplus.com/taiwanplustv)、[CNA](https://www.channelnewsasia.com/watch) 和 [mewatch](https://www.mewatch.sg/list/Mediacorp-Channels-229205) 核对。

### 湖南卫视

用户反馈原芒果 CDN 线路在 Apple TV 上播放失败。脚本排除该频道来自 `hlsal-ldvt.qing.mgtv.com` 的地址，并优先保留已通过 VPS 连续解码验证的替代线路。替代线路每天仍需通过探测且达到 1080P，失败时自动比较其他 1080P 及以上候选。

## 频道和顺序

1. **央视频道**。CCTV-1 至 CCTV-17，CCTV-5+ 紧跟 CCTV-5，独立 CCTV-4K 放在末尾。
2. **省级卫视**。大陆 31 个省级地区的主卫视和深圳卫视。东方、江苏、浙江、湖南放在前面，随后按脚本中固定顺序排列。
3. **上海地方台**。筛选上海新闻综合、上海都市、东方影视、第一财经、五星体育和部分区台。只收录通过探测的频道。
4. **江苏省台**。筛选江苏新闻、城市、综艺、影视、体育休闲、教育、优漫卡通卫视和江苏国际。江苏卫视列在省级卫视组。
5. **泰州地方台**。筛选泰州新闻综合、公共、教育。
6. **中文海外**。优先筛选凤凰卫视、TVB 翡翠台、TVB 明珠台、TVB 无线新闻台、TVB Plus、ViuTV、香港电台、HOY、TVBS 亚洲台、TVBS 新闻台、台视新闻、民视新闻、新加坡 Channel 5、Channel 8、Channel U 等（优先 1080P，接受 720P 兜底）。
7. **马来西亚频道**。筛选 Media Prima 的 TV3、华语频道 8TV，以及 RTM 的 TV1、TV2、TV Okey 和 Berita RTM。相关频道可在 [Tonton](https://browse.tonton.com.my/live) 和 [RTMKlik](https://rtmklik.rtm.gov.my/) 核对。
8. **日本频道**。筛选 NHK WORLD-JAPAN（NHK 面向国际观众的英语直播）和 Rチャンネル分发的 TOKYO MX 精选、日テレNEWS、FNN プライムオンライン、日テレNEWSセレクト、共同通信 News、ウェザーニュースLiVE。日本国内台的同步直播入口见下方。
9. **国际媒体**。筛选 BBC News、CNN International、CNN US、France 24 English、DW English、Bloomberg TV、新加坡 CNA、CNA Originals 和 TaiwanPlus。

境外分组按 4K、1080P、720P 排列，同档按频道表排序。只有通过直播和画质探测的频道会显示。

NHK 综合、日本电视台、朝日电视台、TBS、富士电视台及东京电视台等日本地面台的官方同步直播通常通过 [NHK ONE](https://www.nhk.or.jp/nhkone/) 或 [TVer](https://tver.jp/) 观看。TVer 实时播放针对手机、平板及电脑，电视端应用没有实时直播；也不保证日本境外或 VPN 使用。因此不会把未经授权的第三方转播地址冒充官方稳定直连。日本候选可以核对 [NHK WORLD-JAPAN](https://www3.nhk.or.jp/nhkworld/en/live/)、[Rチャンネル](https://channel.rakuten.co.jp/service/) 的频道信息。

东方卫视和江苏卫视列在省级卫视组。上海、江苏省台、泰州等分组仅在有合格直播时显示。GitHub Actions 的探测结果反映运行器所在网络，实际换台和播放体验以播放器端为准。

## GitHub 自动发布

订阅地址为 `https://gavin-gu-oss.github.io/iptv-curated-feed/CCTV-Satellite-HD.m3u`。公开仓库 `iptv-curated-feed` 由 GitHub Actions 运行 `.github/workflows/refresh.yml`，每天北京时间 05:23 和 17:41 自动筛选（避开 UTC 00:00 调度高峰），也可手动运行。每次读取 `docs/CCTV-Satellite-HD.m3u` 作为上一版，从 `config/*.m3u` 和公开上游重新筛选；成功时将结果提交到 `docs` 并通过独立的 `deploy` 任务部署 Pages。频道骤降达到保护阈值时，流程失败并保留已发布版本。GitHub 调度可能仍有轻微延迟，实际更新时间见 M3U 的 `# Updated` 标记。

首次启用时，在仓库 Settings → Pages 将 Build and deployment 设为 GitHub Actions，然后手动运行一次 Refresh IPTV playlist。仅发布验证后的 M3U 和 `.nojekyll`。

## 维护与手动更新

本仓库是 IPTV 筛选、配置和发布的唯一正式工程。日常运行全部由 GitHub Actions 和 GitHub Pages 完成，无需 VPS、Caddy 或 systemd 定时器。

- 手动更新：进入 Actions → Refresh IPTV playlist → Run workflow。
- 日志：在对应运行记录中查看 Verify and select live channels 及 Publish playlist 步骤。
- 新增候选：按频道修改 `config/candidates.m3u`、`config/regional.m3u`、`config/overseas.m3u` 或 `config/international.m3u`，使用 UTF-8 M3U 格式，每条 `#EXTINF` 下方放一个地址。同一频道可配置多个候选。
- 异常保护：上游下载或单路探测出现 HTTP 协议异常时跳过该候选；有效频道覆盖率骤降时保留上一版，不发布空文件。
- 播放器直接访问片源，GitHub Pages 提供订阅文件。

## 数据来源

每日上游地址见 `iptv_refresh.py` 的 `SOURCES`。主要使用 [Guovin IPTV-API](https://github.com/Guovin/iptv-api)、[suxuang/myIPTV](https://github.com/suxuang/myIPTV)、[walke2019/MYIPTV](https://github.com/walke2019/MYIPTV)、[iptv-org](https://github.com/iptv-org/iptv)（含 `cn.m3u` 与 `hk.m3u`）、[91 直播](https://www.91zhibo.net/iptv/)、[best-fan](https://github.com/best-fan/iptv-sources)、[vbskycn](https://github.com/vbskycn/iptv)、[jisoypub](https://github.com/jisoypub/iptv)、[IPTV-Collector](https://github.com/Chaniug/IPTV-Collector) 和 [JSIPTV](https://github.com/ldm168168/IPTV-2)。本地候选补充了 [上海公开候选](https://github.com/wangjiezhe/wcb1969-iptv)等地址。

地方频道补充候选见 [`config/regional.m3u`](config/regional.m3u)。频道可到各地广电入口核对。[上海看看新闻](https://live.kankanews.com/huikan)、[江苏荔枝网](https://live.jstv.com/)、[泰州广电](https://www.tz2100.com/)。

境外候选和频道身份可核对以下来源，候选仍需逐条通过 GitHub Actions 探测。 [凤凰卫视](https://www.phoenixtv.com/channel)、[香港电台](https://www.rthk.hk/tools/appstore/2023/index_tv.html)、[TVBS 新闻](https://news.tvbs.com.tw/live/news4live/18)、[台视新闻](https://news.ttv.com.tw/LIVE/xzmjijloQDA)、[大爱电视](https://daai.tv/) 、[美国中文电视](https://www.sinovision.net/sys_msg/about_us/)。

## 更新记录

- **2026-12-19** | **更新人**：顾朋 / Gemini
  - **更新内容**：修改 `iptv_refresh.py` 与 `README.md`，将央视频道与省级卫视（51 个核心频道）升级为双链（主链 + 备用链）筛选与输出模式，按“画面更好、连接更快”确定主链并优先从不同主机选取备用链；去掉核心频道显示名中的画质后缀以确保 IPTV 播放器自动合并为单个频道入口；同步将覆盖率防骤降保护改为按唯一频道数统计，并在日志中输出双链/单链统计。
  - **更新原因**：满足核心央视与省级卫视均具备 1080P 及以上双链路冗余、且在播放器频道页仅显示单一频道并支持随时切换备用线路的使用需求。
