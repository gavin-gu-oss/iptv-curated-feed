import concurrent.futures
from collections import deque
import datetime
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo


DIRECTORY = Path(os.environ.get('IPTV_CURATED_DIRECTORY', '/var/lib/iptv-curated'))
PLAYLIST = DIRECTORY / 'CCTV-Satellite-HD.m3u'
SEED = DIRECTORY / 'seed.m3u'
EXTRA = DIRECTORY / 'extra.m3u'
REGIONAL_SEED = DIRECTORY / 'regional.m3u'
OVERSEAS_SEED = DIRECTORY / 'overseas.m3u'
INTERNATIONAL_SEED = DIRECTORY / 'international.m3u'
SOURCES = (
    'https://www.91zhibo.net/iptv/live.m3u',
    'https://raw.githubusercontent.com/best-fan/iptv-sources/main/cn_all_status.m3u8',
    'https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u',
    'https://raw.githubusercontent.com/jisoypub/iptv/main/ipv4.m3u',
    'https://guovin.github.io/iptv-api/ipv4.m3u',
    'https://iptv-org.github.io/iptv/countries/cn.m3u',
    'https://chaniug.github.io/IPTV-Collector/iptv-cn.m3u',
    'https://raw.githubusercontent.com/ldm168168/IPTV-2/main/JSIPTV.m3u',
)
CCTV = tuple('CCTV-' + n for n in (
    '1 2 3 4 5 5+ 6 7 8 9 10 11 12 13 14 15 16 17'.split()
)) + ('CCTV-4K',)
SATELLITE = tuple(s + '卫视' for s in (
    '东方 江苏 浙江 湖南 北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 安徽 东南 江西 山东 河南 湖北 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆 深圳'.split()
))
SHANGHAI = ('上海新闻综合', '上海都市', '东方影视', '第一财经', '五星体育', '上海纪实人文', '上海新纪实', '上海教育', '哈哈炫动', '上海浦东电视台', '上海嘉定电视台', '上海崇明电视台')
JIANGSU = ('江苏新闻', '江苏城市', '江苏综艺', '江苏影视', '江苏体育休闲', '江苏教育',
           '优漫卡通卫视', '江苏国际')
NANJING = ('南京新闻综合', '南京教育科技', '南京十八·生活', '南京文旅纪录')
TAIZHOU = ('泰州新闻综合', '泰州公共', '泰州教育')
JIANGSU_LOCAL = ('苏州新闻综合', '苏州社会经济', '苏州文化生活', '苏州电影娱乐', '苏州生活资讯', '苏州影像长廊', '无锡新闻综合', '南通新闻综合', '徐州新闻综合')
OVERSEAS = (
    '凤凰卫视资讯台', '凤凰卫视中文台', 'TVBS亚洲台', '港台电视31', '港台电视32', 'HOY TV', 'HOY资讯台',
    '港台电视33', '港台电视34', '港台电视35', 'HOY 76',
    '澳门资讯', '澳视澳门', '澳门综艺', '澳门体育', '澳门-Macau', '台视新闻台', '客家电视台',
    '大爱一台', '大爱二台', '大爱电视PLUS', '美国中文电视',
    '民视新闻台', '壹新闻', '原住民族电视台', '人间卫视',
    '新加坡 Channel 8', '新加坡 Channel U',
)
JAPAN = ('NHK WORLD-JAPAN', 'TOKYO MX 精选频道', '日テレNEWS', 'FNNプライムオンライン', 'ウェザーニュースLiVE')
INTERNATIONAL = ('BBC News', 'CNN International', 'CNN US', 'France 24 English', 'DW English', 'Bloomberg TV', 'CNA 新加坡亚洲新闻台', 'TaiwanPlus')
GROUPS = {
    '央视频道': CCTV,
    '省级卫视': SATELLITE,
    '上海地方台': SHANGHAI,
    '江苏省台': JIANGSU,
    '南京地方台': NANJING,
    '泰州地方台': TAIZHOU,
    '江苏地方台': JIANGSU_LOCAL,
    '中文海外': OVERSEAS,
    '日本频道': JAPAN,
    '国际媒体': INTERNATIONAL,
}
CHANNEL_GROUP = {name: group for group, names in GROUPS.items() for name in names}
ALIASES = {
    '上海卫视': '东方卫视', '上海东方卫视': '东方卫视', '福建东南卫视': '东南卫视',
    '福建卫视': '东南卫视', '上视新闻': '上海新闻综合',
    '上海台新闻综合': '上海新闻综合', '上海新闻频道': '上海新闻综合', '上海新闻': '上海新闻综合',
    '上海都市频道': '上海都市', '都市频道': '上海都市', '上海东方影视': '东方影视',
    '上海第一财经': '第一财经', '上海五星体育': '五星体育', '上海哈哈炫动': '哈哈炫动',
    '纪实人文': '上海纪实人文', '江苏公共新闻': '江苏新闻', '江苏体育': '江苏体育休闲',
    '南京新闻': '南京新闻综合', '南京教科': '南京教育科技', '南京十八': '南京十八·生活',
    '泰州综合': '泰州新闻综合', '江苏泰州新闻综合': '泰州新闻综合',
    '江苏泰州公共': '泰州公共', '江苏泰州教育': '泰州教育',
    '苏州综合': '苏州新闻综合', '苏州4K': '苏州影像长廊', '徐州综合': '徐州新闻综合',
    'TVBS ASIA': 'TVBS亚洲台', 'TVBS亚洲': 'TVBS亚洲台',
}
NAMES = tuple(sorted(set(CHANNEL_GROUP) | ALIASES.keys(), key=len, reverse=True))
QUALITY = {2160: '4K', 1080: '1080P', 720: '720P'}
HUNAN_PRIMARY = 'http://107.150.60.122/live/hnwshd.m3u8'
PREFER_UHD = {'CCTV-1', 'CCTV-4K', 'CCTV-16', '湖南卫视', '东方卫视', '江苏卫视', '浙江卫视', '北京卫视', '深圳卫视', '广东卫视'}.union(OVERSEAS, JAPAN, INTERNATIONAL)
UA = 'Mozilla/5.0 (compatible; Personal-IPTV-Playlist/1.0)'
NANJING_HLS_HOSTS = {'nklive.nbs.cn', 'nklive1.nbs.cn', 'nklive2.nbs.cn'}
NANJING_PLAYBACK_UA = 'Lavf/59.27.100'
EPHEMERAL = {'auth_key', 'livekey', 'access_token', 'token', 'expires', 'expire'}


def channel_name(label):
    label = unicodedata.normalize('NFKC', label).strip().upper()
    label = re.sub(r'^\[[^\]]+\]\s*', '', label)
    cctv = re.match(r'^(?:CCTV|中央电视台)[-_ ]*(4K|\d{1,2}\+?)(?![0-9.K])', label.replace('PLUS', '+'))
    if cctv:
        return 'CCTV-' + cctv.group(1)
    if label.startswith(('CCTV', '中央电视台')):
        return None
    name = next((name for name in NAMES if label.startswith(name.upper())), None)
    return ALIASES.get(name, name)


def entries(text):
    name = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('#EXTINF:'):
            name = channel_name(line.rsplit(',', 1)[-1])
            if name is None:
                meta = re.search(r'\btvg-name="([^"]+)"', line)
                name = channel_name(meta[1]) if meta else None
        elif line and not line.startswith('#'):
            if name in CHANNEL_GROUP:
                yield name, line
            name = None


def public_url(url):
    if not url or len(url) > 2048 or any(c.isspace() or c in ';|<>' for c in url):
        raise ValueError('Invalid URL')
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None:
        raise ValueError('Unsupported URL')
    for entry in socket.getaddrinfo(parsed.hostname, parsed.port, socket.AF_INET, socket.SOCK_STREAM):
        if not ipaddress.ip_address(entry[4][0]).is_global:
            raise ValueError('Non-public IP address')
    return url


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def stream_user_agent(url):
    return NANJING_PLAYBACK_UA if urllib.parse.urlsplit(url).hostname in NANJING_HLS_HOSTS else UA


def download(url, max_bytes):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), PublicRedirects())
    request = urllib.request.Request(public_url(url), headers={'User-Agent': stream_user_agent(url)})
    with opener.open(request, timeout=4) as response:
        result = response.read(max_bytes + 1)
        if len(result) > max_bytes:
            raise ValueError('Response is too large')
        return response.geturl(), result.decode('utf-8-sig')


def candidate_urls(channel, urls):
    hosts = {}
    for url in dict.fromkeys(urls):
        try:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or ':' in parsed.hostname:
                continue
            if channel == '湖南卫视' and parsed.hostname == 'hlsal-ldvt.qing.mgtv.com':
                continue
            query_keys = {key.lower() for key, _ in urllib.parse.parse_qsl(parsed.query)}
            if not query_keys.intersection(EPHEMERAL) and not parsed.path.lower().endswith(('.mp4', '.flv', '.mp3', '.zip')):
                hosts.setdefault(parsed.hostname, deque()).append(url)
        except ValueError:
            continue
    while hosts:
        for host, choices in list(hosts.items()):
            yield choices.popleft()
            if not choices:
                del hosts[host]


def live_variant(url):
    for _ in range(3):
        final_url, text = download(url, 262144)
        if not text.startswith('#EXTM3U') or '#EXT-X-ENDLIST' in text or '#EXT-X-PLAYLIST-TYPE:VOD' in text:
            return None
        if '#EXT-X-TARGETDURATION:' in text and '#EXTINF:' in text:
            for line in text.splitlines():
                if line.strip() and not line.startswith('#'):
                    public_url(urllib.parse.urljoin(final_url, line.strip()))
            return final_url
        variants = []
        lines = text.splitlines()
        for info, uri in zip(lines, lines[1:]):
            if info.startswith('#EXT-X-STREAM-INF:') and uri.strip() and not uri.startswith('#'):
                height = re.search(r'RESOLUTION=\d+x(\d+)', info, re.I)
                variants.append((int(height[1]) if height else 0, uri.strip()))
        if not variants:
            return None
        url = urllib.parse.urljoin(final_url, max(variants)[1])
    return None


def probe(url):
    started = time.monotonic()
    try:
        variant = live_variant(url)
        if variant is None:
            return None
        args = [
            '/usr/bin/ffprobe', '-v', 'error', '-protocol_whitelist', 'http,https,tcp,tls,crypto',
            '-rw_timeout', '4500000', '-analyzeduration', '1750000', '-probesize', '1000000',
            '-user_agent', stream_user_agent(variant), '-f', 'hls', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height,codec_name', '-of', 'json', variant,
        ]
        result = subprocess.run(args, capture_output=True, timeout=11, check=True)
        for stream in json.loads(result.stdout)['streams']:
            w, h = stream.get('width'), stream.get('height')
            if stream.get('codec_name') not in {'h264', 'hevc'} or not isinstance(w, int) or not isinstance(h, int):
                continue
            for minimum_width, quality in ((3840, 2160), (1440, 1080), (960, 720)):
                if w >= minimum_width and h >= quality:
                    return quality, time.monotonic() - started, url, variant
    except (OSError, ValueError, KeyError, http.client.HTTPException, subprocess.SubprocessError):
        return None
    return None


def select(item):
    channel, urls = item
    best = None
    deadline = time.monotonic() + 75
    for url in list(candidate_urls(channel, urls))[:22]:
        if time.monotonic() >= deadline:
            break
        result = probe(url)
        if result is None:
            continue
        if channel == '湖南卫视' and url == HUNAN_PRIMARY and result[0] >= 1080:
            return channel, result
        if best is None or (result[0], -result[1]) > (best[0], -best[1]):
            best = result
        if best[0] == 2160 or (best[0] == 1080 and best[1] < 4 and channel not in PREFER_UHD):
            break
    return channel, best


def read_candidates():
    candidates = {channel: [] for channel in CHANNEL_GROUP}
    for path in (PLAYLIST, REGIONAL_SEED, EXTRA, SEED, OVERSEAS_SEED, INTERNATIONAL_SEED):
        if path.is_file():
            for name, url in entries(path.read_text(encoding='utf-8')):
                candidates[name].append(url)

    def fetch_feed(source):
        try:
            _, data = download(source, 2 * 1024 * 1024)
        except (OSError, ValueError, http.client.HTTPException) as error:
            print(f'Feed unavailable: {urllib.parse.urlsplit(source).hostname}, {type(error).__name__}', flush=True)
            return []
        return list(entries(data)) if data.startswith('#EXTM3U') else []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for feed in pool.map(fetch_feed, SOURCES):
            for name, url in feed:
                candidates[name].append(url)
    return candidates


def write_result(selected):
    if PLAYLIST.is_file():
        former = sum(1 for _ in entries(PLAYLIST.read_text(encoding='utf-8')))
        if len(selected) < former - max(2, former // 5):
            print(f'Coverage dropped from {former} to {len(selected)}; keeping the last published file.', flush=True)
            return False
    if not selected:
        print('No qualified streams; keeping the last published file.', flush=True)
        return False
    updated = datetime.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(timespec='seconds')
    lines = ['#EXTM3U', f'# Updated {updated}']
    regional_order = {'中文海外': 1, '日本频道': 2, '国际媒体': 3}
    ordered = sorted(selected, key=lambda item: (
        regional_order.get(CHANNEL_GROUP[item[0]], 0),
        -item[1] if CHANNEL_GROUP[item[0]] in regional_order else 0,
    ))
    for name, height, url in ordered:
        group = CHANNEL_GROUP[name]
        quality = QUALITY[height]
        lines.extend([f'#EXTINF:-1 tvg-id="{name}" tvg-name="{name}" group-title="{group}",{name} {quality}', url])
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=DIRECTORY, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write('\n'.join(lines) + '\n')
            output.flush()
            os.fsync(output.fileno())
            temporary.chmod(0o644)
            temporary.replace(PLAYLIST)
        finally:
            temporary.unlink(missing_ok=True)
    counts = ', '.join(f'{label}={sum(h == height for _, h, _ in selected)}' for height, label in QUALITY.items())
    print(f'Published {len(selected)} channels: {counts}', flush=True)
    return True


def main():
    candidates = read_candidates()
    seen_urls = set()
    selected = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for name, result in pool.map(select, candidates.items()):
            if result:
                height, _, url, variant = result
                if variant not in seen_urls:
                    seen_urls.add(variant)
                    selected.append((name, height, url))
    present = {name for name, _, _ in selected}
    for group, names in GROUPS.items():
        missing = [name for name in names if name not in present]
        print(f'{group}: {len(names) - len(missing)}/{len(names)}; missing: {", ".join(missing) or "none"}', flush=True)
    return 0 if write_result(selected) else 2


if __name__ == '__main__':
    sys.exit(main())
