import time, json, re
from selenium import webdriver
from selenium.webdriver.edge.options import Options

options = Options()
options.add_argument('--headless=new')
options.add_argument('--disable-gpu')
options.add_argument('--no-sandbox')
options.add_argument('--disable-blink-features=AutomationControlled')
options.add_argument('--window-size=1920,1080')
options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
options.add_experimental_option('excludeSwitches', ['enable-automation'])
options.add_experimental_option('useAutomationExtension', False)

driver = webdriver.Edge(options=options)
driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
    'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined}); window.chrome = {runtime: {}};'
})

print('Loading page...')
driver.get('https://www.iqiyi.com/w_19ru1ecgf1.html')

# Wait for tvid to load
tvid = None
for i in range(10):
    time.sleep(3)
    tvid = driver.execute_script('return window.playbackPageStageStatus ? window.playbackPageStageStatus._tvid : null')
    if tvid and tvid != '':
        print(f'tvid found after {i*3}s: {tvid}')
        break
    print(f'  [{i*3}s] waiting... _tvid = "{tvid}"')

if not tvid:
    print('ERROR: tvid not found')
    driver.quit()
    exit(1)

# Try to get vid and other info
vid = driver.execute_script('''
    var result = {};
    if (window.playbackPageStageStatus) {
        result.tvid = window.playbackPageStageStatus._tvid;
        result.vid = window.playbackPageStageStatus.playInfo.bid || "";
        result.vip = window.playbackPageStageStatus.playInfo.isVIPMovie;
        result.vipUser = window.playbackPageStageStatus.playInfo.isVIPUser;
    }
    return JSON.stringify(result);
''')
print(f'Player info: {vid}')
player_info = json.loads(vid)

# Try to find the video_id from other sources
# Check if the tvid can be used directly
video_id = player_info.get('vid', '')

# Try to find VMS/m3u8 URL from the page
page_html = driver.page_source
m3u8_urls = re.findall(r'(https?://[^"\s]*\.m3u8[^"\s]*)', page_html)
print(f'm3u8 URLs in page: {m3u8_urls[:5]}')

# Get all script content
scripts = re.findall(r'<script[^>]*>(.*?)</script>', page_html, re.DOTALL)

# Search for video API response data
for i, script in enumerate(scripts):
    if 'tvInfoJs' in script:
        print(f'Script {i} contains tvInfoJs: {script[:500]}')
    if 'm3utx' in script or 'm3u' in script:
        print(f'Script {i} contains m3u: {script[:500]}')
    if '"vidl"' in script or 'stream' in script.lower():
        print(f'Script {i} contains vidl/stream: {script[:500]}')

# Try to find the vid in the page's React/data stores
page_data_patterns = [
    (r'"vid"\s*:\s*"([a-f0-9]+)"', 'vid'),
    (r'"video_id"\s*:\s*"([a-f0-9]+)"', 'video_id'),
]
for pattern, name in page_data_patterns:
    matches = re.findall(pattern, page_html, re.IGNORECASE)
    if matches:
        print(f'{name} in page: {list(set(matches))[:10]}')

driver.quit()

# If we don't have a vid, we need to find it
# The API needs both tvid and vid
# For m3u8 streams, the vid might not be needed
if not video_id:
    print('\nNo vid found, will try alternative methods...')
    # Try to construct vid from other data
    # For newer iQiyi API, vid might be the same or not needed

print(f'\nFinal: tvid={tvid}, video_id/ bid={video_id}')
