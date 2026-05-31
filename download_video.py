import urllib.request, json, time, hashlib, gzip, os, sys

def get_fresh_stream_url(tvid, vid):
    """Get fresh m3u8 stream URL from iQiyi API"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://www.iqiyi.com/',
    }

    key = 'd5fb4bd9d50c4be6948c97edd7254b0e'
    src = '76f90cbd92f94a2e925d83e8ccd22cb7'

    t = int(time.time() * 1000)
    sc = hashlib.md5(bytes(str(t) + key + vid, 'utf-8')).hexdigest()

    url = f'http://cache.m.iqiyi.com/tmts/{tvid}/{vid}/?t={t}&sc={sc}&src={src}&tvid={tvid}'
    req = urllib.request.Request(url, headers=headers)
    resp = opener.open(req, timeout=15)
    raw = resp.read()
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    data = json.loads(raw)

    if data.get('code') != 'A00000':
        raise Exception(f"API error: {data.get('code')} - {data.get('msg', '')}")

    # Get all available streams and pick the best quality
    streams = data['data'].get('vidl', [])
    if not streams:
        # Fall back to the main stream
        return data['data']['m3utx'], data['data'].get('screenSize', 'unknown')

    # Sort by vd (higher is better) and fsc (higher is better)
    # vd mapping: 1=360p, 2=480p, 4=720p, 17=720p H265, 21=504p H265, 25=360p H265
    # We want the highest quality non-H265 (for compatibility) or H265 (for quality)
    best = None
    best_score = -1
    for s in streams:
        vd = s.get('vd', 0)
        fsc = s.get('fsc', 0)
        # Prefer f4v format for compatibility
        is_h265 = s.get('fileFormat') == 'H265'
        # Score: resolution weight + bitrate weight, slight penalty for H265
        score = vd * 10 + fsc + (0 if is_h265 else 5)
        if score > best_score:
            best_score = score
            best = s

    if best:
        return best['m3utx'], best.get('screenSize', 'unknown'), best.get('vd', 0), best.get('fsc', 0)
    return streams[0]['m3utx'], streams[0].get('screenSize', 'unknown'), streams[0].get('vd', 0), streams[0].get('fsc', 0)

# Main
tvid = '7922685809'
vid = '7922685809'

print('Getting fresh stream URL...')
m3u8_url, resolution, quality, bitrate = get_fresh_stream_url(tvid, vid)
print(f'Resolution: {resolution}, Quality: vd={quality}, Bitrate: fsc={bitrate}')
print(f'M3U8 URL: {m3u8_url[:120]}...')

# Now download using yt-dlp or Python
# Since ffmpeg isn't available, let's download the TS segments and concatenate
print('\nDownloading video segments...')

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Referer': 'https://www.iqiyi.com/',
}

# First, get the m3u8 playlist
req = urllib.request.Request(m3u8_url, headers=headers)
try:
    resp = opener.open(req, timeout=30)
    playlist = resp.read().decode('utf-8')

    # Parse the m3u8 playlist
    lines = playlist.strip().split('\n')
    segments = []
    for line in lines:
        line = line.strip()
        if line and not line.startswith('#'):
            if line.startswith('http'):
                segments.append(line)
            else:
                # Relative URL - resolve against base
                base = m3u8_url.rsplit('/', 1)[0]
                segments.append(base + '/' + line)

    print(f'Found {len(segments)} segments')
    print(f'First segment: {segments[0][:100]}...')

    # Create output directory for segments
    out_dir = 'C:/Users/LENOVO/Desktop/视频下载/segments'
    os.makedirs(out_dir, exist_ok=True)

    # Download all segments
    total = len(segments)
    all_data = b''
    for i, seg_url in enumerate(segments):
        try:
            req = urllib.request.Request(seg_url, headers=headers)
            resp = opener.open(req, timeout=30)
            seg_data = resp.read()
            all_data += seg_data

            if (i + 1) % 10 == 0 or i == total - 1:
                pct = (i + 1) / total * 100
                print(f'  Downloaded {i+1}/{total} ({pct:.1f}%) - {len(all_data)/1024/1024:.1f} MB')
        except Exception as e:
            print(f'  Error downloading segment {i}: {e}')
            # Try to continue

    if all_data:
        output_path = 'C:/Users/LENOVO/Desktop/视频下载/iqiyi_video.ts'
        with open(output_path, 'wb') as f:
            f.write(all_data)
        print(f'\nSaved TS file: {output_path} ({len(all_data)/1024/1024:.1f} MB)')
        print('Note: TS file can be played directly or converted to MP4 with ffmpeg')
        print('To convert to MP4, install ffmpeg and run:')
        print(f'  ffmpeg -i "{output_path}" -c copy "iqiyi_video.mp4"')
    else:
        print('ERROR: No data downloaded')

except urllib.error.HTTPError as e:
    print(f'HTTP Error: {e.code} - {e.reason}')
    if e.code == 502:
        print('The stream URL may have expired. Trying a different approach...')
        print('Using yt-dlp directly with the iQiyi URL...')
