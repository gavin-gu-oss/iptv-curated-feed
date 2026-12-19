import concurrent.futures
from collections import deque
import datetime
import functools
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

socket.setdefaulttimeout(6)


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
    'https://raw.githubusercontent.com/Guovin/iptv-api/gd/output/result.m3u',
    'https://raw.githubusercontent.com/suxuang/myIPTV/main/ipv4.m3u',
    'https://raw.githubusercontent.com/walke2019/MYIPTV/main/output/result.m3u',
    'https://iptv-org.github.io/iptv/countries/cn.m3u',
    'https://iptv-org.github.io/iptv/countries/hk.m3u',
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
TAIZHOU = ('泰州新闻综合', '泰州公共', '泰州教育')
OVERSEAS = (
    '凤凰卫视资讯台', '凤凰卫视中文台', '凤凰卫视香港台',
    'TVB翡翠台', 'TVB明珠台', 'TVB无线新闻台', 'TVB Plus', 'ViuTV',
    'TVBS亚洲台', '港台电视31', '港台电视32', 'HOY TV', 'HOY资讯台',
    '港台电视33', '港台电视34', '港台电视35', 'HOY 76',
    '台视新闻台', 'TVBS新闻台', '客家电视台',
    '大爱一台', '大爱二台', '大爱电视PLUS', '美国中文电视',
    '民视新闻台', '壹新闻', '原住民族电视台', '人间卫视',
    '新加坡 Channel 8', '新加坡 Channel U', '新加坡 Channel 5',
)
MALAYSIA = ('马来西亚 8TV', '马来西亚 TV3', 'RTM TV1', 'RTM TV2', 'RTM TV Okey', 'Berita RTM')
JAPAN = ('NHK WORLD-JAPAN', 'TOKYO MX 精选频道', '日テレNEWS', 'FNNプライムオンライン',
         '日テレNEWSセレクト', '共同通信News', 'ウェザーニュースLiVE')
INTERNATIONAL = ('BBC News', 'CNN International', 'CNN US', 'France 24 English', 'DW English', 'Bloomberg TV', 'CNA 新加坡亚洲新闻台', 'CNA Originals', 'TaiwanPlus')
GROUPS = {
    '央视频道': CCTV,
    '省级卫视': SATELLITE,
    '上海地方台': SHANGHAI,
    '江苏省台': JIANGSU,
    '泰州地方台': TAIZHOU,
    '中文海外': OVERSEAS,
    '马来西亚频道': MALAYSIA,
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
    '泰州综合': '泰州新闻综合', '江苏泰州新闻综合': '泰州新闻综合',
    '江苏泰州公共': '泰州公共', '江苏泰州教育': '泰州教育',
    'TVBS ASIA': 'TVBS亚洲台', 'TVBS亚洲': 'TVBS亚洲台',
    '凤凰中文': '凤凰卫视中文台', '凤凰中文台': '凤凰卫视中文台',
    '鳳凰衛視中文台': '凤凰卫视中文台', '鳳凰中文': '凤凰卫视中文台', 'PHOENIX CHINESE': '凤凰卫视中文台',
    '凤凰资讯': '凤凰卫视资讯台', '凤凰资讯台': '凤凰卫视资讯台',
    '鳳凰衛視資訊台': '凤凰卫视资讯台', '鳳凰資訊': '凤凰卫视资讯台', 'PHOENIX INFONEWS': '凤凰卫视资讯台',
    '凤凰香港': '凤凰卫视香港台', '凤凰香港台': '凤凰卫视香港台',
    '鳳凰衛視香港台': '凤凰卫视香港台', '鳳凰香港': '凤凰卫视香港台', 'PHOENIX HONG KONG': '凤凰卫视香港台',
    '翡翠台': 'TVB翡翠台', '香港翡翠台': 'TVB翡翠台', 'TVB JADE': 'TVB翡翠台', 'TVB翡翠': 'TVB翡翠台',
    '明珠台': 'TVB明珠台', '香港明珠台': 'TVB明珠台', 'TVB PEARL': 'TVB明珠台', 'TVB明珠': 'TVB明珠台',
    'TVB无綫新闻台': 'TVB无线新闻台', 'TVB無綫新聞台': 'TVB无线新闻台',
    'TVB无线新闻': 'TVB无线新闻台', 'TVB无綫新闻': 'TVB无线新闻台', 'TVB無綫新聞': 'TVB无线新闻台',
    'TVB新闻台': 'TVB无线新闻台', 'TVB新聞台': 'TVB无线新闻台',
    '无线新闻台': 'TVB无线新闻台', '无綫新闻台': 'TVB无线新闻台', '無綫新聞台': 'TVB无线新闻台',
    '无线新闻': 'TVB无线新闻台', '无綫新闻': 'TVB无线新闻台', '無綫新聞': 'TVB无线新闻台',
    'TVB NEWS': 'TVB无线新闻台', 'TVB I-NEWS': 'TVB无线新闻台',
    'TVB J2': 'TVB Plus', '无线J2': 'TVB Plus', '无綫J2': 'TVB Plus', '無綫J2': 'TVB Plus', 'J2台': 'TVB Plus',
    'VIU TV': 'ViuTV',
    'RTHK TV 31': '港台电视31', 'RTHK 31': '港台电视31', '港台31': '港台电视31',
    'RTHK TV 32': '港台电视32', 'RTHK 32': '港台电视32', '港台32': '港台电视32',
    'RTHK TV 33': '港台电视33', 'RTHK 33': '港台电视33', '港台33': '港台电视33',
    'RTHK TV 34': '港台电视34', 'RTHK 34': '港台电视34', '港台34': '港台电视34',
    'RTHK TV 35': '港台电视35', 'RTHK 35': '港台电视35', '港台35': '港台电视35',
    '香港开电视': 'HOY TV', '香港開電視': 'HOY TV', 'HOY77': 'HOY TV', 'HOY 77': 'HOY TV',
    'HOY INFOTAINMENT': 'HOY资讯台', 'HOY資訊台': 'HOY资讯台', 'HOY78': 'HOY资讯台', 'HOY 78': 'HOY资讯台',
}
NAMES = tuple(sorted(set(CHANNEL_GROUP) | ALIASES.keys(), key=len, reverse=True))
QUALITY = {2160: '4K', 1080: '1080P', 720: '720P'}
CORE_GROUPS = {'央视频道', '省级卫视'}
CORE_STREAMS_PER_CHANNEL = 2
MIN_CORE_CHANNELS = 35
HUNAN_PRIMARY = 'http://107.150.60.122/live/hnwshd.m3u8'
# Hosts/domains known to serve fake App-promo QR loops or stale looped recordings.
BLOCKED_HOSTS = {'122.152.202.33', '61.221.215.25'}
BLOCKED_HOST_SUFFIXES = ('cnlive.club',)
PREFER_UHD = {'CCTV-1', 'CCTV-4K', 'CCTV-16', '湖南卫视', '东方卫视', '江苏卫视', '浙江卫视', '北京卫视', '深圳卫视', '广东卫视'}.union(OVERSEAS, MALAYSIA, JAPAN, INTERNATIONAL)
# Keep a non-browser UA: browser-like UAs trigger CloudFront 403 WAF checks on RTM feeds.
UA = 'Mozilla/5.0 (compatible; Personal-IPTV-Playlist/1.0)'
FFPROBE = shutil.which('ffprobe') or '/usr/bin/ffprobe'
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


@functools.lru_cache(maxsize=4096)
def _verify_public_host(hostname, port):
    entries_info = socket.getaddrinfo(hostname, port, socket.AF_INET, socket.SOCK_STREAM)
    if not entries_info:
        raise ValueError('No public IPv4 address')
    for entry in entries_info:
        if not ipaddress.ip_address(entry[4][0]).is_global:
            raise ValueError('Non-public IP address')
    return True


def public_url(url):
    if not url or len(url) > 2048 or any(c.isspace() or c in ';|<>' for c in url):
        raise ValueError('Invalid URL')
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None:
        raise ValueError('Unsupported URL')
    host = parsed.hostname.lower().rstrip('.')
    if host in BLOCKED_HOSTS or any(host == s or host.endswith('.' + s) for s in BLOCKED_HOST_SUFFIXES):
        raise ValueError('Blocked host')
    _verify_public_host(parsed.hostname, parsed.port)
    return url


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def decode_text(raw):
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', errors='replace')


def download(url, max_bytes, timeout=5):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), PublicRedirects())
    request = urllib.request.Request(public_url(url), headers={'User-Agent': UA})
    with opener.open(request, timeout=timeout) as response:
        result = response.read(max_bytes + 1)
        if len(result) > max_bytes:
            raise ValueError('Response is too large')
        return response.geturl(), decode_text(result)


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


def probe(url, min_quality=720):
    started = time.monotonic()
    try:
        variant = live_variant(url)
        if variant is None:
            return None
        args = [
            FFPROBE, '-v', 'error', '-protocol_whitelist', 'http,https,tcp,tls,crypto',
            '-rw_timeout', '4500000', '-analyzeduration', '1750000', '-probesize', '1000000',
            '-user_agent', UA, '-f', 'hls', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height,codec_name', '-of', 'json', variant,
        ]
        result = subprocess.run(args, capture_output=True, timeout=11, check=True)
        for stream in json.loads(result.stdout).get('streams', []):
            w, h = stream.get('width'), stream.get('height')
            if stream.get('codec_name') not in {'h264', 'hevc'} or not isinstance(w, int) or not isinstance(h, int):
                continue
            for minimum_width, quality in ((3840, 2160), (1440, 1080), (960, 720)):
                if quality < min_quality:
                    continue
                if w >= minimum_width and h >= quality:
                    return quality, time.monotonic() - started, url, variant
    except (OSError, ValueError, KeyError, http.client.HTTPException, subprocess.SubprocessError):
        return None
    return None


def _stream_rank(channel, result):
    quality, elapsed, url, _ = result
    is_hunan_primary = int(channel == '湖南卫视' and url == HUNAN_PRIMARY and quality >= 1080)
    return is_hunan_primary, quality, -elapsed


def _pick_streams(channel, qualified, target):
    ordered = sorted(qualified.values(), key=lambda r: _stream_rank(channel, r), reverse=True)
    if target <= 1 or len(ordered) <= 1:
        return ordered[:target]
    picked = []
    used_hosts = set()
    for item in ordered:
        host = (urllib.parse.urlsplit(item[2]).hostname or '').lower()
        if host not in used_hosts:
            picked.append(item)
            used_hosts.add(host)
            if len(picked) == target:
                return picked
    picked_variants = {item[3] for item in picked}
    for item in ordered:
        if item[3] not in picked_variants:
            picked.append(item)
            picked_variants.add(item[3])
            if len(picked) == target:
                break
    return picked


def select(item):
    channel, urls = item
    is_core = CHANNEL_GROUP[channel] in CORE_GROUPS
    target = CORE_STREAMS_PER_CHANNEL if is_core else 1
    min_quality = 1080 if is_core else 720
    max_candidates = 30 if is_core else 22
    deadline = time.monotonic() + (95 if is_core else 75)
    qualified = {}
    for url in list(candidate_urls(channel, urls))[:max_candidates]:
        if time.monotonic() >= deadline:
            break
        result = probe(url, min_quality=min_quality)
        if result is None:
            continue
        variant = result[3]
        prev = qualified.get(variant)
        if prev is None or _stream_rank(channel, result) > _stream_rank(channel, prev):
            qualified[variant] = result
        if target == 1:
            best = next(iter(qualified.values()))
            if best[0] == 2160 or (best[0] == 1080 and best[1] < 4 and channel not in PREFER_UHD):
                break
        else:
            picked = _pick_streams(channel, qualified, target)
            if len(picked) == target:
                hosts = {(urllib.parse.urlsplit(r[2]).hostname or '').lower() for r in picked}
                if len(hosts) >= target:
                    primary, backup = picked[0], picked[1]
                    if channel in PREFER_UHD:
                        if primary[0] == 2160 and backup[0] >= 1080 and backup[1] < 4:
                            break
                    elif primary[0] >= 1080 and primary[1] < 4 and backup[0] >= 1080 and backup[1] < 6:
                        break
    return channel, _pick_streams(channel, qualified, target)


def read_candidates():
    candidates = {channel: [] for channel in CHANNEL_GROUP}
    for path in (PLAYLIST, REGIONAL_SEED, EXTRA, SEED, OVERSEAS_SEED, INTERNATIONAL_SEED):
        if path.is_file():
            for name, url in entries(path.read_text(encoding='utf-8')):
                candidates[name].append(url)

    def fetch_feed(source):
        host = urllib.parse.urlsplit(source).hostname
        last_error = None
        for attempt in range(2):
            try:
                _, data = download(source, 2 * 1024 * 1024, timeout=12)
                matched = list(entries(data)) if data.lstrip().startswith('#EXTM3U') else []
                print(f'Feed loaded: {host} ({urllib.parse.urlsplit(source).path}) -> {len(matched)} candidates', flush=True)
                return matched
            except (OSError, ValueError, http.client.HTTPException) as error:
                last_error = error
                if attempt == 0:
                    time.sleep(1.5)
        print(f'Feed unavailable: {host}, {type(last_error).__name__}', flush=True)
        return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for feed in pool.map(fetch_feed, SOURCES):
            for name, url in feed:
                candidates[name].append(url)
    return candidates


def write_result(selected):
    if not selected:
        print('No qualified streams; keeping the last published file.', flush=True)
        return False
    unique_channels = {name for name, _, _ in selected}
    core_total = sum(len(GROUPS[g]) for g in CORE_GROUPS)
    core_count = sum(CHANNEL_GROUP[name] in CORE_GROUPS for name in unique_channels)
    if core_count < MIN_CORE_CHANNELS:
        print(f'Core coverage dropped to {core_count}/{core_total} (min {MIN_CORE_CHANNELS}); keeping the last published file.', flush=True)
        return False
    former = None
    if PLAYLIST.is_file():
        former = len({name for name, _ in entries(PLAYLIST.read_text(encoding='utf-8'))})
        if len(unique_channels) < former - max(3, former // 4):
            print(f'Coverage dropped from {former} to {len(unique_channels)} channels; keeping the last published file.', flush=True)
            return False
    updated = datetime.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(timespec='seconds')
    lines = ['#EXTM3U', f'# Updated {updated}']
    regional_order = {'中文海外': 1, '马来西亚频道': 2, '日本频道': 3, '国际媒体': 4}
    ordered = sorted(selected, key=lambda item: (
        regional_order.get(CHANNEL_GROUP[item[0]], 0),
        -item[1] if CHANNEL_GROUP[item[0]] in regional_order else 0,
    ))
    for name, height, url in ordered:
        group = CHANNEL_GROUP[name]
        # Core groups omit the quality suffix so primary + backup share identical titles and merge in IPTV players.
        display_name = name if group in CORE_GROUPS else f'{name} {QUALITY[height]}'
        lines.extend([f'#EXTINF:-1 tvg-id="{name}" tvg-name="{name}" group-title="{group}",{display_name}', url])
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
    delta = f', delta {len(unique_channels) - former:+d} vs previous {former}' if former is not None else ''
    print(f'Published {len(unique_channels)} channels ({len(selected)} streams, core {core_count}/{core_total}{delta}): {counts}', flush=True)
    return True


def main():
    candidates = read_candidates()
    seen_urls = set()
    selected = []
    stream_counts = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for name, results in pool.map(select, candidates.items()):
            for height, _, url, variant in results:
                if variant not in seen_urls:
                    seen_urls.add(variant)
                    selected.append((name, height, url))
                    stream_counts[name] = stream_counts.get(name, 0) + 1
    present = {name for name, _, _ in selected}
    for group, names in GROUPS.items():
        missing = [name for name in names if name not in present]
        if group in CORE_GROUPS:
            dual = sum(stream_counts.get(name, 0) >= CORE_STREAMS_PER_CHANNEL for name in names)
            single = sum(stream_counts.get(name, 0) == 1 for name in names)
            print(f'{group}: {len(names) - len(missing)}/{len(names)} (dual={dual}, single={single}); missing: {", ".join(missing) or "none"}', flush=True)
        else:
            print(f'{group}: {len(names) - len(missing)}/{len(names)}; missing: {", ".join(missing) or "none"}', flush=True)
    return 0 if write_result(selected) else 2


if __name__ == '__main__':
    sys.exit(main())
