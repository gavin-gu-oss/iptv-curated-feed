# 央视与卫视 M3U 每日筛选

这个项目每天从公开播放列表收集候选，实测直播清单和视频分辨率，再生成 Apple TV 等播放器可订阅的 `CCTV-Satellite-HD.m3u`。GitHub Actions 每天北京时间 08:17 执行筛选，GitHub Pages 提供播放器订阅地址。

## 每天怎么筛

| 步骤 | 执行规则 |
| --- | --- |
| 收集候选 | 先读上一版播放列表、`regional.m3u`、本地 `extra.m3u`、可选的 `seed.m3u`、`overseas.m3u` 和 `international.m3u`，再并发拉取脚本中列出的公开上游。每个上游限 2 MiB，单个上游失败时记录日志并继续。 |
| 统一频道名 | 以脚本里的频道表为准。例如 `CCTV5PLUS` 归为 `CCTV-5+`，`上海卫视` 归为 `东方卫视`，`福建东南卫视` 归为 `东南卫视`。同一频道的不同画质合在一起比较。`CCTV-4`、`CCTV-4K` 和 `CCTV-5+` 各有独立条目。 |
| 过滤地址 | 只探测能解析到公网 IPv4 的 HTTP(S) 地址。排除明显的录播扩展名、含临时凭据参数的地址、组播及私网地址。按来源主机轮流取候选，单频道最多尝试 22 路，约 75 秒的预算用完后停止开始新探测。 |
| 检查直播 | 读取 HLS 清单，检查直播分片并排除有结束标记或标为 VOD 的清单。遇到多码率清单，选择声明分辨率最高的变体进行探测。最后用 FFprobe 读取实际的视频编码和画面尺寸。南京广电官方 HLS 使用 Debian 12 自带的 FFmpeg 客户端标识探测。 |
| 选择画质 | 接受 H.264 或 HEVC。达到 `3840×2160` 标为 4K，达到 `1440×1080` 标为 1080P，达到 `960×720` 标为 720P。每档同时要求宽、高达标。优先高档，同档优先探测耗时较短的地址。拿到 4K 就结束。普通频道拿到 4 秒内探测成功的 1080P 也可结束，重点频道会继续找 4K。 |
| 生成 M3U | 每台只保留一路，按频道表输出。若不同标签解析到同一个变体地址，只保留顺序靠前的频道。播放器收到原始入口，便于上游处理跳转和自适应。 |
| 发布或保留上一版 | 先完整写入临时文件，再原子替换。零合格源时保留旧文件。若新版本频道数下降超过 `max(2, 上一版频道数 // 5)`，也保留旧文件。小幅波动时，某台没有合格源就会从当日清单省略，日志列出缺项。 |

港、台、新加坡的候选地址收录在 `config/overseas.m3u` 和 `config/international.m3u`。部分频道会按地区限制播出，实际能否播放取决于播放器所用的网络。节目表和直播入口可在 [香港电台](https://www.rthk.hk/tv)、[民视新闻网](https://www.ftvnews.com.tw/Live_list.aspx)、[TaiwanPlus](https://www.taiwanplus.com/taiwanplustv)、[CNA](https://www.channelnewsasia.com/watch) 和 [mewatch](https://www.mewatch.sg/list/Mediacorp-Channels-229205) 核对。

### 湖南卫视

用户反馈原芒果 CDN 线路在 Apple TV 上播放失败。脚本排除该频道来自 `hlsal-ldvt.qing.mgtv.com` 的地址，并优先保留已通过 VPS 连续解码验证的替代线路。替代线路每天仍需通过探测且达到 1080P，失败时自动比较其他候选，可降到 720P。

## 频道和顺序

1. **央视频道**。CCTV-1 至 CCTV-17，CCTV-5+ 紧跟 CCTV-5，独立 CCTV-4K 放在末尾。
2. **省级卫视**。大陆 31 个省级地区的主卫视和深圳卫视。东方、江苏、浙江、湖南放在前面，随后按脚本中固定顺序排列。
3. **上海地方台**。筛选上海新闻综合、上海都市、东方影视、第一财经、五星体育和部分区台。只收录通过探测的频道。
4. **江苏省台**。筛选江苏新闻、城市、综艺、影视、体育休闲、教育、优漫卡通卫视和江苏国际。江苏卫视列在省级卫视组。
5. **南京地方台**。筛选南京新闻综合、教育科技、十八·生活和文旅纪录。
6. **泰州地方台**。筛选泰州新闻综合、公共、教育。
7. **江苏地方台**。筛选苏州、无锡、南通、徐州等其他城市的频道。苏州候选包括新闻综合、社会经济、文化生活、电影娱乐、生活资讯和影像长廊。
8. **中文海外**。包含港澳台及其他地区的中文频道，重点筛选凤凰卫视、TVBS、香港电台、HOY、澳门广播电视、台视、民视、台湾原住民族电视台、新加坡 Channel 8、Channel U 和北美中文电视等。当前 TVBS 亚洲台和澳门体育已通过 1080P 连续解码验证。候选来自公开广播机构或分发方。同一频道选择可播的最高档，组内按 4K、1080P、720P 排列，同档按脚本内的频道顺序排列。只有通过直播与画质检查的频道会显示。
9. **日本频道**。筛选 NHK WORLD-JAPAN（NHK 面向国际观众的英语直播）、TOKYO MX 精选频道、日テレNEWS、FNNプライムオンライン、ウェザーニュースLiVE。后四项是日本 Rチャンネル公开分发的精选节目、新闻或天气频道，不等同于对应地面台整台同步直播；不收录购物台。仅在达到视频画质门槛、且直播探测通过时显示。部分线路只对日本境内开放。
10. **国际媒体**。BBC News、CNN International、CNN US、France 24 English、DW English、Bloomberg TV、新加坡 CNA 和 TaiwanPlus。只收录通过 HLS 直播、分辨率及连续解码检查的候选，组内按 4K、1080P、720P 排列，同档按频道表排序。

NHK 综合、日本电视台、朝日电视台、TBS、富士电视台及东京电视台等日本地面台的官方同步直播通常通过 [NHK ONE](https://www.nhk.or.jp/nhkone/) 或 [TVer](https://tver.jp/) 观看。TVer 实时播放针对手机、平板及电脑，电视端应用没有实时直播；也不保证日本境外或 VPN 使用。因此不会把未经授权的第三方转播地址冒充官方稳定直连。日本候选可以核对 [NHK WORLD-JAPAN](https://www3.nhk.or.jp/nhkworld/en/live/)、[Rチャンネル](https://channel.rakuten.co.jp/service/) 的频道信息。

东方卫视和江苏卫视列在省级卫视组。上海、江苏省台、南京、泰州等分组仅在有合格直播时显示。VPS 的探测结果反映服务器所在网络，实际换台和播放体验以播放器端为准。

## GitHub 自动发布

订阅地址为 `https://gavin-gu-oss.github.io/iptv-curated-feed/CCTV-Satellite-HD.m3u`。公开仓库 `iptv-curated-feed` 由 GitHub Actions 运行 `.github/workflows/refresh.yml`，每天北京时间 08:17 自动筛选，也可手动运行。每次读取 `docs/CCTV-Satellite-HD.m3u` 作为上一版，从 `config/*.m3u` 和公开上游重新筛选；成功时将结果提交到 `docs` 并部署 Pages。频道骤降达到保护阈值时，流程失败并保留已发布版本。GitHub 调度可能延迟，实际更新时间见 M3U 的 `# Updated` 标记。

首次启用时，在仓库 Settings → Pages 将 Build and deployment 设为 GitHub Actions，然后手动运行一次 Refresh IPTV playlist。仅发布验证后的 M3U 和 `.nojekyll`。

## 在 Debian 12 VPS 上部署（可选）

准备 Python 3、FFmpeg、systemd 和一个现有 HTTPS 站点。下面的命令在仓库根目录运行。`extra.m3u` 已有自定义候选时，安装命令会保留它，更新候选时可按频道合并 `config/candidates.m3u`。

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends python3 ffmpeg ca-certificates tzdata

getent passwd iptv-curated >/dev/null || \
  sudo useradd --system --user-group --home-dir /var/lib/iptv-curated \
    --shell /usr/sbin/nologin iptv-curated

sudo install -d -m 0755 /opt/iptv-curated
sudo install -d -m 0755 -o iptv-curated -g iptv-curated /var/lib/iptv-curated
sudo install -m 0644 iptv_refresh.py /opt/iptv-curated/iptv_refresh.py
if ! sudo test -e /var/lib/iptv-curated/extra.m3u; then
  sudo install -m 0644 config/candidates.m3u /var/lib/iptv-curated/extra.m3u
fi
sudo install -m 0644 config/regional.m3u /var/lib/iptv-curated/regional.m3u
sudo install -m 0644 config/overseas.m3u /var/lib/iptv-curated/overseas.m3u
sudo install -m 0644 config/international.m3u /var/lib/iptv-curated/international.m3u
sudo install -m 0644 systemd/iptv-refresh.service systemd/iptv-refresh.timer /etc/systemd/system/
```

GCP 如果把 DNS 指向链路本地地址，而且 systemd-resolved 已启用 `127.0.0.53`，加上以下 drop-in。它只为筛选服务改用本机 DNS stub，保留服务对私有地址和云元数据地址的封锁。

```sh
sudo install -D -m 0644 systemd/iptv-refresh.service.d/resolver.conf \
  /etc/systemd/system/iptv-refresh.service.d/resolver.conf
```

```sh
sudo systemctl daemon-reload
sudo systemd-analyze verify iptv-refresh.service iptv-refresh.timer
sudo systemctl start iptv-refresh.service
sudo systemctl enable --now iptv-refresh.timer
```

定时器设为每天 `08:00 Asia/Shanghai`，服务超时为 20 分钟。首次运行完成后，确认 `/var/lib/iptv-curated/CCTV-Satellite-HD.m3u` 文件存在，再由现有 HTTPS 服务把该文件映射到选定的私有路径。仓库提供一份 [Caddy 路由示例](config/Caddyfile.example)。在实际部署中替换路径占位符。M3U 只下发播放地址，播放器直接访问片源。

## 查日志和手动更新

```sh
systemctl list-timers iptv-refresh.timer
sudo systemctl start iptv-refresh.service
sudo journalctl -u iptv-refresh.service -n 50 --no-pager
```

新增候选可以追加到服务器的 `/var/lib/iptv-curated/extra.m3u`，使用 UTF-8 M3U 格式，每条 `#EXTINF` 下方放一个地址。同一频道可在候选文件里写多条。线上产物与私有订阅路径在部署环境中生成。

## 数据来源

每日上游地址见 `iptv_refresh.py` 的 `SOURCES`。主要使用 [Guovin IPTV-API](https://github.com/Guovin/iptv-api)、[iptv-org](https://github.com/iptv-org/iptv)、[91 直播](https://www.91zhibo.net/iptv/)、[best-fan](https://github.com/best-fan/iptv-sources)、[vbskycn](https://github.com/vbskycn/iptv)、[jisoypub](https://github.com/jisoypub/iptv)、[IPTV-Collector](https://github.com/Chaniug/IPTV-Collector) 和 [JSIPTV](https://github.com/ldm168168/IPTV-2)。本地候选补充了 [上海公开候选](https://github.com/wangjiezhe/wcb1969-iptv) 和 [苏州广电公开直连](https://github.com/akiralereal/iptv) 等地址。

地方频道补充候选见 [`config/regional.m3u`](config/regional.m3u)。频道可到各地广电入口核对。[上海看看新闻](https://live.kankanews.com/huikan)、[江苏荔枝网](https://live.jstv.com/)、[南京广电高清直播](https://www.nbs.cn/live/)、[泰州广电](https://www.tz2100.com/)。

境外候选和频道身份可核对以下来源，候选仍需逐条通过 VPS 探测。 [凤凰卫视](https://www.phoenixtv.com/channel)、[香港电台](https://www.rthk.hk/tools/appstore/2023/index_tv.html)、[澳广视](https://www.tdm.com.mo/zh-hant/live)、[台视新闻](https://news.ttv.com.tw/LIVE/xzmjijloQDA)、[大爱电视](https://daai.tv/) 、[美国中文电视](https://www.sinovision.net/sys_msg/about_us/)。
