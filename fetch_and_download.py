"""Fetch iQiyi video stream URL and download via ffmpeg with progress bar"""
import urllib.request, json, time, hashlib, gzip, subprocess, os, sys, re, threading

# --- Config ---
TVID = '7922685809'
VID = '7922685809'
OUTPUT = r'C:\Users\LENOVO\Desktop\视频下载\iqiyi_video.mp4'
FFMPEG = r'C:\Users\LENOVO\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-essentials_build\bin\ffmpeg.exe'
KEY = 'd5fb4bd9d50c4be6948c97edd7254b0e'
SRC = '76f90cbd92f94a2e925d83e8ccd22cb7'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Referer': 'https://www.iqiyi.com/',
}

def format_time(seconds):
    """Format seconds to HH:MM:SS"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h}h{m:02d}m{s:02d}s"
    return f"{m:02d}:{s:02d}"

def format_size(size_bytes):
    """Format bytes to human-readable"""
    if size_bytes < 1024 * 1024:
        return f"{size_bytes/1024:.1f}KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes/1024/1024:.1f}MB"
    else:
        return f"{size_bytes/1024/1024/1024:.2f}GB"

def draw_progress_bar(current, total, speed, size, width=40):
    """Draw an ASCII progress bar"""
    pct = min(current / total * 100, 100) if total > 0 else 0
    filled = int(width * current / total) if total > 0 else 0
    bar = '#' * filled + '-' * (width - filled)
    eta_seconds = (total - current) / speed if speed > 0 else 0
    return (f'\r  [{bar}] {pct:5.1f}% | {format_time(current)}/{format_time(total)}'
            f' | {format_size(size)} | speed={speed:.1f}x | ETA: {format_time(eta_seconds)}')

# --- Step 1: Get fresh stream URL ---
print('=' * 65)
print('  iQiyi 视频下载器')
print('=' * 65)
print()
print('[1/3] 获取视频流地址...')

proxy_handler = urllib.request.ProxyHandler({})
opener = urllib.request.build_opener(proxy_handler)

t = int(time.time() * 1000)
sc = hashlib.md5(bytes(str(t) + KEY + VID, 'utf-8')).hexdigest()
api_url = f'http://cache.m.iqiyi.com/tmts/{TVID}/{VID}/?t={t}&sc={sc}&src={SRC}&tvid={TVID}'

req = urllib.request.Request(api_url, headers=HEADERS)
resp = opener.open(req, timeout=15)
raw = resp.read()
if raw[:2] == b'\x1f\x8b':
    raw = gzip.decompress(raw)
data = json.loads(raw)

if data.get('code') != 'A00000':
    print(f'  [ERR] API 错误: {data.get("code")} - {data.get("msg", "")}')
    sys.exit(1)

# Pick best quality
streams = data['data'].get('vidl', [])
best = None
for s in streams:
    if best is None or (s.get('vd', 0) * 10 + s.get('fsc', 0)) > (best.get('vd', 0) * 10 + best.get('fsc', 0)):
        if s.get('fileFormat') != 'H265':
            best = s
if not best:
    best = streams[0]

m3u8_url = best['m3utx']
duration_sec = data['data'].get('duration', 0)  # duration in seconds
resolution = best.get('screenSize', 'unknown')
vd = best.get('vd', '?')
fsc = best.get('fsc', '?')

print(f'  [OK] 画质: vd={vd} | 分辨率: {resolution} | 码率: fsc={fsc}')
print(f'  [OK] 时长: {format_time(duration_sec)} ({duration_sec/3600:.1f} 小时)')
print()

# --- Step 2: Download via ffmpeg with progress ---
print('[2/3] 开始下载 (ffmpeg 流复制, 不重新编码)...')
print()

# Build ffmpeg command
cmd = [
    FFMPEG,
    '-user_agent', HEADERS['User-Agent'],
    '-headers', f'Referer: {HEADERS["Referer"]}\r\n',
    '-i', m3u8_url,
    '-c', 'copy',
    '-bsf:a', 'aac_adtstoasc',
    '-progress', 'pipe:1',   # machine-readable progress to stdout
    '-nostats',               # suppress default stderr stats
    '-y',
    OUTPUT
]

# Also add -loglevel to get speed info on stderr
cmd_no_quiet = [
    FFMPEG,
    '-user_agent', HEADERS['User-Agent'],
    '-headers', f'Referer: {HEADERS["Referer"]}\r\n',
    '-i', m3u8_url,
    '-c', 'copy',
    '-bsf:a', 'aac_adtstoasc',
    '-y',
    OUTPUT
]

# Use Popen to capture stderr in real-time
proc = subprocess.Popen(
    cmd_no_quiet,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    bufsize=1,
    universal_newlines=True,
    encoding='utf-8',
    errors='replace',
)

# Parse ffmpeg stderr for progress
start_time = time.time()
last_print = 0
total_size = 0
current_time_sec = 0

# Use a separate thread to avoid blocking
def read_stderr():
    global current_time_sec, total_size
    for line in proc.stderr:
        # Parse time=HH:MM:SS.MS
        time_match = re.search(r'time=(\d+):(\d+):(\d+)\.(\d+)', line)
        if time_match:
            h, m, s, ms = map(int, time_match.groups())
            current_time_sec = h * 3600 + m * 60 + s + ms / 100.0

        # Parse size=
        size_match = re.search(r'size=\s*(\d+)(kB|MB)?', line)
        if size_match:
            val = int(size_match.group(1))
            unit = size_match.group(2)
            if unit == 'MB':
                total_size = val * 1024 * 1024
            else:
                total_size = val * 1024  # kB

stderr_thread = threading.Thread(target=read_stderr, daemon=True)
stderr_thread.start()

# Main progress display loop
try:
    while proc.poll() is None:
        elapsed = time.time() - start_time
        speed = current_time_sec / elapsed if elapsed > 0 and current_time_sec > 0 else 0

        if duration_sec > 0:
            bar = draw_progress_bar(current_time_sec, duration_sec, speed, total_size)
            # Only update every 0.2s to avoid flicker
            if time.time() - last_print > 0.2:
                sys.stdout.write(bar)
                sys.stdout.flush()
                last_print = time.time()

        time.sleep(0.2)

    # Final update
    elapsed = time.time() - start_time
    speed = current_time_sec / elapsed if elapsed > 0 and current_time_sec > 0 else 0
    if duration_sec > 0:
        sys.stdout.write(draw_progress_bar(duration_sec, duration_sec, speed, total_size))
        sys.stdout.flush()
    print()
    print()

finally:
    proc.wait()

if proc.returncode == 0:
    size_mb = os.path.getsize(OUTPUT) / 1024 / 1024
    elapsed = time.time() - start_time
    print(f'[3/3] [OK] 下载完成!')
    print(f'  文件: {OUTPUT}')
    print(f'  大小: {size_mb:.1f} MB')
    print(f'  耗时: {format_time(elapsed)}')
else:
    print(f'[ERR] ffmpeg 出错 (exit {proc.returncode})')
    sys.exit(1)
