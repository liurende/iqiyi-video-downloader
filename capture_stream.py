import time, json, re
from selenium import webdriver
from selenium.webdriver.edge.options import Options

options = Options()
options.add_argument('--headless=new')
options.add_argument('--disable-gpu')
options.add_argument('--no-sandbox')
options.add_argument('--disable-blink-features=AutomationControlled')
options.add_argument('--window-size=1920,1080')
options.add_argument('--autoplay-policy=no-user-gesture-required')
options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
options.add_experimental_option('excludeSwitches', ['enable-automation'])
options.add_experimental_option('useAutomationExtension', False)

driver = webdriver.Edge(options=options)
driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
    'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined}); window.chrome = {runtime: {}};'
})

# Enable network monitoring via CDP
driver.execute_cdp_cmd('Network.enable', {})

# Collect all network requests
captured_urls = []

def capture_request(request, **kwargs):
    url = request.get('url', '')
    if any(kw in url for kw in ['tmts', 'mixer', 'dash', 'm3u8', 'vms', 'vps', 'mp4', 'flv', 'm3utx', 'tvInfoJs']):
        captured_urls.append(('REQUEST', url))
        print(f'[REQ] {url}')

def capture_response(response, **kwargs):
    url = response.get('url', '')
    if any(kw in url for kw in ['tmts', 'mixer', 'dash', 'm3u8', 'vms', 'vps', 'mp4', 'flv', 'm3utx', 'tvInfoJs']):
        captured_urls.append(('RESPONSE', url))
        print(f'[RES] {url}')

driver.request_interceptor = capture_request
# Note: Selenium 4 doesn't have response interceptor, but we can use CDP

# Also listen via CDP
driver.execute_cdp_cmd('Network.setRequestInterception', {
    'patterns': [{'urlPattern': '*'}]
})

print('Loading page...')
driver.get('https://www.iqiyi.com/w_19ru1ecgf1.html')

# Wait for player to load and start playing
for i in range(15):
    time.sleep(2)
    try:
        tvid = driver.execute_script('return window.playbackPageStageStatus ? window.playbackPageStageStatus._tvid : null')
        state = driver.execute_script('return window.playbackPageStageStatus ? window.playbackPageStageStatus._state : null')
        print(f'  [{i*2}s] tvid={tvid}, state={state}')
    except:
        pass

# Try to get the video URL from the player
print('\nTrying to get video URLs from player...')
js_queries = [
    # Get the video element's current source
    """var v = document.querySelector('video'); return v ? JSON.stringify({src: v.src, currentSrc: v.currentSrc}) : null""",
    # Try to get from the player's internal state
    """try { var p = document.querySelector('.iqp-player'); var data = p && p.__vue__ ? 'vue' : 'not vue'; return data; } catch(e) { return 'error: '+e.message; }""",
    # Get all blob URLs
    """var blobs = []; var videos = document.querySelectorAll('video'); videos.forEach(function(v) { if(v.src.startsWith('blob:')) blobs.push(v.src); }); return JSON.stringify(blobs)""",
]

for query in js_queries:
    try:
        result = driver.execute_script(query)
        if result:
            print(f'Query: {query[:80]}...')
            print(f'Result: {result}')
    except Exception as e:
        print(f'Error: {e}')

# Also try to get the MSE source buffers
print('\nChecking Media Source...')
ms_query = """
try {
    var v = document.querySelector('video');
    if (v && v.srcObject) return 'has srcObject';
    if (v && v.src.startsWith('blob:')) return 'blob URL: ' + v.src;
    return 'no src';
} catch(e) { return 'error: ' + e.message; }
"""
print(f'Media: {driver.execute_script(ms_query)}')

print(f'\nTotal captured video-related URLs: {len(captured_urls)}')
for typ, url in captured_urls:
    print(f'  [{typ}] {url}')

driver.quit()
