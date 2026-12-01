import logging
import os
import random
import time
import sys
import threading
import json
import hashlib
import re
import subprocess
from datetime import datetime, timedelta

selenium_modules = None

def import_selenium_modules():
    global selenium_modules
    if selenium_modules is None:
        from selenium import webdriver
        from selenium.webdriver import ActionChains
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.chrome.webdriver import WebDriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.wait import WebDriverWait
        from selenium.common import TimeoutException
        
        selenium_modules = {
            'webdriver': webdriver,
            'ActionChains': ActionChains,
            'Options': Options,
            'Service': Service,
            'WebDriver': WebDriver,
            'By': By,
            'EC': EC,
            'WebDriverWait': WebDriverWait,
            'TimeoutException': TimeoutException
        }
    return selenium_modules

def unload_selenium_modules():
    global selenium_modules
    if selenium_modules is not None:
        modules_to_remove = [
            'selenium',
            'selenium.webdriver',
            'selenium.webdriver.chrome',
            'selenium.webdriver.chrome.options',
            'selenium.webdriver.chrome.service',
            'selenium.webdriver.chrome.webdriver',
            'selenium.webdriver.common',
            'selenium.webdriver.common.by',
            'selenium.webdriver.support',
            'selenium.webdriver.support.expected_conditions',
            'selenium.webdriver.support.wait',
            'selenium.common'
        ]
        
        for module in modules_to_remove:
            if module in sys.modules:
                del sys.modules[module]
        
        selenium_modules = None

def setup_sigchld_handler():
    import signal
    
    def sigchld_handler(signum, frame):
        while True:
            try:
                pid, status = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    break
            except ChildProcessError:
                break
            except Exception:
                break
    
    if os.name == 'posix':
        signal.signal(signal.SIGCHLD, sigchld_handler)
        logger.info("已设置子进程自动回收机制")

def cleanup_zombie_processes():
    try:
        if os.name == 'posix':
            try:
                result = subprocess.run(['pgrep', '-f', 'chrome|chromedriver'], 
                                      capture_output=True, text=True, timeout=5)
                if result.stdout:
                    pids = result.stdout.strip().split('\n')
                    zombie_count = 0
                    
                    for pid in pids:
                        if pid:
                            try:
                                stat_result = subprocess.run(['ps', '-p', pid, '-o', 'stat='], 
                                                           capture_output=True, text=True, timeout=2)
                                if 'Z' in stat_result.stdout:
                                    zombie_count += 1
                            except:
                                pass
                    
                    if zombie_count > 0:
                        logger.info(f"检测到 {zombie_count} 个僵尸进程")
                        subprocess.run(['pkill', '-9', '-f', 'chrome.*--type='], 
                                     timeout=5, stderr=subprocess.DEVNULL)
            except:
                pass
    except Exception as e:
        logger.debug(f"僵尸进程清理失败: {e}")

def get_random_user_agent(account_id: str) -> str:
    import datetime
    base_date = datetime.date(2022, 3, 29)
    base_version = 100
    days_diff = (datetime.date.today() - base_date).days
    current_ver = base_version + (days_diff // 32)
    
    user_agents = [
        f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{current_ver}.0.0.0 Safari/537.36",
        f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{current_ver-1}.0.0.0 Safari/537.36",
        f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{current_ver-2}.0.0.0 Safari/537.36",
    ]
    
    account_hash = hashlib.md5(account_id.encode()).hexdigest()
    seed = int(account_hash[:8], 16)
    rng = random.Random(seed)
    return rng.choice(user_agents)

def generate_fingerprint_script(account_id: str):
    account_hash = hashlib.md5(account_id.encode()).hexdigest()
    seed = int(account_hash[:8], 16)
    rng = random.Random(seed)
    
    webgl_vendors = [
        ("Intel Inc.", "Intel Iris Xe Graphics"),
        ("Intel Inc.", "Intel UHD Graphics 770"),
        ("NVIDIA Corporation", "NVIDIA GeForce RTX 4070/PCIe/SSE2"),
        ("NVIDIA Corporation", "NVIDIA GeForce RTX 3060/PCIe/SSE2"),
        ("AMD", "AMD Radeon RX 7800 XT"),
    ]
    vendor, renderer = rng.choice(webgl_vendors)
    
    hardware_concurrency = rng.choice([4, 6, 8, 12, 16])
    device_memory = rng.choice([8, 16, 32])
    languages = [["zh-CN", "zh"], ["zh-CN", "en-US"]]
    language = rng.choice(languages)
    canvas_noise_seed = rng.randint(1, 1000000)
    audio_noise = rng.uniform(0.00001, 0.0001)
    plugins_length = rng.randint(0, 5)
    
    fingerprint_script = f"""
    (function() {{
        'use strict';
        
        const getParameterProxyHandler = {{
            apply: function(target, thisArg, args) {{
                const param = args[0];
                if (param === 37445) return '{vendor}';
                if (param === 37446) return '{renderer}';
                return Reflect.apply(target, thisArg, args);
            }}
        }};
        
        try {{
            const originalGetParameter = WebGLRenderingContext.prototype.getParameter;
            WebGLRenderingContext.prototype.getParameter = new Proxy(originalGetParameter, getParameterProxyHandler);
        }} catch(e) {{}}
        
        try {{
            const originalGetParameter2 = WebGL2RenderingContext.prototype.getParameter;
            WebGL2RenderingContext.prototype.getParameter = new Proxy(originalGetParameter2, getParameterProxyHandler);
        }} catch(e) {{}}
        
        const noiseSeed = {canvas_noise_seed};
        function seededRandom(seed) {{
            const x = Math.sin(seed) * 10000;
            return x - Math.floor(x);
        }}
        
        const originalToDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function(type, quality) {{
            const canvas = this;
            const ctx = canvas.getContext('2d');
            if (ctx) {{
                const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
                const data = imageData.data;
                for (let i = 0; i < data.length; i += 4) {{
                    if (seededRandom(noiseSeed + i) < 0.01) {{
                        data[i] = data[i] ^ 1;
                        data[i+1] = data[i+1] ^ 1;
                    }}
                }}
                ctx.putImageData(imageData, 0, 0);
            }}
            return originalToDataURL.apply(this, arguments);
        }};
        
        const audioNoise = {audio_noise};
        if (window.OfflineAudioContext) {{
            const originalGetChannelData = AudioBuffer.prototype.getChannelData;
            AudioBuffer.prototype.getChannelData = function(channel) {{
                const result = originalGetChannelData.call(this, channel);
                for (let i = 0; i < result.length; i += 100) {{
                    const noise = Math.sin({canvas_noise_seed} + i) * audioNoise;
                    result[i] = result[i] + noise;
                }}
                return result;
            }};
        }}
        
        Object.defineProperty(navigator, 'hardwareConcurrency', {{ get: () => {hardware_concurrency} }});
        Object.defineProperty(navigator, 'deviceMemory', {{ get: () => {device_memory} }});
        Object.defineProperty(navigator, 'languages', {{ get: () => {language} }});
        Object.defineProperty(navigator, 'language', {{ get: () => '{language[0]}' }});
        Object.defineProperty(navigator, 'plugins', {{
            get: () => {{
                return {{ length: {plugins_length}, item: () => null, namedItem: () => null, refresh: () => {{}}, [Symbol.iterator]: function* () {{}} }};
            }}
        }});
        Object.defineProperty(navigator, 'webdriver', {{ get: () => undefined }});
        window.chrome = {{ runtime: {{}}, loadTimes: function() {{}}, csi: function() {{}}, app: {{}} }};
    }})();
    """
    return fingerprint_script

def init_selenium(account_id: str, proxy: str = None):
    modules = import_selenium_modules()
    webdriver = modules['webdriver']
    Options = modules['Options']
    Service = modules['Service']
    
    ops = Options()
    ops.add_argument("--no-sandbox")
    ops.add_argument("--disable-dev-shm-usage")
    ops.add_argument("--disable-extensions")
    ops.add_argument("--disable-plugins")
    
    if proxy:
        ops.add_argument(f"--proxy-server=http://{proxy}")
        logger.info(f"浏览器已配置代理: {proxy}")
    
    user_agent = get_random_user_agent(account_id)
    ops.add_argument(f"--user-agent={user_agent}")
    logger.info(f"使用 User-Agent: {user_agent[:50]}...")
    
    if debug:
        ops.add_experimental_option("detach", True)
    
    ops.add_argument("--window-size=1920,1080")
    
    if linux:
        ops.add_argument("--headless")
        ops.add_argument("--disable-gpu")
        chromedriver_path = "/usr/bin/chromedriver"
        
        if os.path.exists(chromedriver_path):
            logger.info(f"使用 Docker 镜像的 ChromeDriver: {chromedriver_path}")
            service = Service(chromedriver_path)
        else:
            logger.info("使用 Selenium Manager 自动管理 ChromeDriver")
            service = Service()
        
        return webdriver.Chrome(service=service, options=ops)
    else:
        service = Service()
        return webdriver.Chrome(service=service, options=ops)

def dismiss_modal_confirm(driver, timeout):
    modules = import_selenium_modules()
    WebDriverWait = modules['WebDriverWait']
    EC = modules['EC']
    By = modules['By']
    TimeoutException = modules['TimeoutException']

    wait = WebDriverWait(driver, min(timeout, 5))
    try:
        confirm = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//footer[contains(@id,'modal') and contains(@id,'footer')]//button[contains(normalize-space(.), '确认')]")
            )
        )
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", confirm)
        except Exception:
            pass
        time.sleep(0.2)
        confirm.click()
        logger.info("已关闭弹窗：确认")
        time.sleep(0.5)
        return True
    except TimeoutException:
        return False
    except Exception:
        try:
            confirm = driver.find_element(By.XPATH, "//button[contains(normalize-space(.), '确认') and contains(@class,'btn')]")
            driver.execute_script("arguments[0].click();", confirm)
            logger.info("已关闭弹窗：确认")
            time.sleep(0.5)
            return True
        except Exception:
            return False

REWARD_DIALOG_MARKERS = ["选择今日奖励", "每天可任选一种奖励"]

# 雨云新版签到卡片（Vue 组件 DailyCheckIn）的真实结构：
#   div.daily-check-in
#     h4.daily-check-in__title      选择今日奖励
#     p.daily-check-in__status      每天可任选一种奖励
#     button.daily-check-in__reward   ×2
#       span.daily-check-in__amount   500 积分 / 抽奖券 × 1
#       span.daily-check-in__hint     可提现或抵扣续费 / 适用于普通奖池
# 点击某个 button 后才会弹腾讯 TCaptcha，验证通过才提交 submitTask
DAILY_STATE_JS = r"""
const norm = s => (s || '').replace(/\s+/g, '');
const card = document.querySelector('.daily-check-in');
if (!card) return {present: false};
const q = sel => { const e = card.querySelector(sel); return e ? norm(e.textContent) : ''; };
return {
    present: true,
    title: q('.daily-check-in__title'),
    status: q('.daily-check-in__status'),
    options: Array.from(card.querySelectorAll('.daily-check-in__reward')).map(b => ({
        text: norm(b.textContent), disabled: !!b.disabled
    })),
    html: (card.outerHTML || '').slice(0, 1200)
};
"""

REWARD_PROBE_JS = r"""
const markers = arguments[0];
const visible = e => !!(e.getClientRects().length);
const norm = s => (s || '').replace(/\s+/g, '');
const nodes = Array.from(document.querySelectorAll('div,section,p,span,h1,h2,h3,h4,header'));
let best = null;
for (const e of nodes) {
    if (!visible(e)) continue;
    const t = norm(e.textContent);
    if (!t || t.length > 80) continue;
    if (markers.some(m => t.includes(m))) {
        if (!best || t.length < norm(best.textContent).length) best = e;
    }
}
return !!best;
"""

# 兜底方案：类名变了之后仍按文案找卡片
REWARD_CLICK_JS = r"""
const pref = arguments[0];
const markers = arguments[1];
const visible = e => !!(e.getClientRects().length);
const norm = s => (s || '').replace(/\s+/g, '');

const all = Array.from(document.querySelectorAll('div,section,p,span,h1,h2,h3,h4,header,button'));
let anchor = null;
for (const e of all) {
    if (!visible(e)) continue;
    const t = norm(e.textContent);
    if (!t || t.length > 80) continue;
    if (markers.some(m => t.includes(m))) {
        if (!anchor || t.length < norm(anchor.textContent).length) anchor = e;
    }
}
if (!anchor) return {ok: false, reason: 'dialog-not-found'};

const preferKw = (pref === 'lottery') ? ['抽奖券', '抽奖'] : ['积分'];
const fallbackKw = (pref === 'lottery') ? ['积分'] : ['抽奖券', '抽奖'];
const allKw = preferKw.concat(fallbackKw);

const countCand = el => Array.from(el.querySelectorAll('*')).filter(e =>
    e.children.length === 0 && visible(e) && allKw.some(k => norm(e.textContent).includes(k))
).length;

let root = anchor;
let bestCount = 0;
for (let i = 0; i < 6; i++) {
    const p = root.parentElement;
    if (!p) break;
    const t = norm(p.textContent);
    if (t.length > 400) break;
    if (!markers.some(m => t.includes(m))) break;
    const c = countCand(p);
    if (bestCount > 0 && c > bestCount) break;
    root = p;
    bestCount = c;
    const sig = ((p.className || '') + ' ' + (p.getAttribute('role') || '')).toLowerCase();
    if (/dialog|modal|popup|drawer/.test(sig)) break;
}

let opt = null;
for (const kws of [preferKw, fallbackKw]) {
    let cand = null;
    for (const e of Array.from(root.querySelectorAll('*'))) {
        if (!visible(e)) continue;
        if (e.children.length > 0) continue;
        const t = norm(e.textContent);
        if (!t || t.length > 30) continue;
        if (kws.some(k => t.includes(k))) {
            if (!cand || t.length < norm(cand.textContent).length) cand = e;
        }
    }
    if (cand) { opt = cand; break; }
}
if (!opt) return {ok: false, reason: 'option-not-found'};

let card = opt;
for (let i = 0; i < 6; i++) {
    if (!card.parentElement || card.parentElement === root) break;
    card = card.parentElement;
    const r = card.getBoundingClientRect();
    if (r.width > 200 && r.height > 50) break;
}
if (card.disabled) return {ok: false, reason: 'option-disabled'};
try { card.scrollIntoView({block: 'center'}); } catch (e) {}
card.click();
return {ok: true, text: norm(opt.textContent), cls: String(card.className || '')};
"""


def get_daily_reward_state(driver):
    """读取签到卡片状态，用于判断该不该点、点了没反应是为什么"""
    try:
        st = driver.execute_script(DAILY_STATE_JS)
        return st if isinstance(st, dict) else None
    except Exception:
        return None


def is_reward_dialog_visible(driver):
    """文案兜底判断：卡片上的「选择今日奖励」是否出现"""
    try:
        return bool(driver.execute_script(REWARD_PROBE_JS, REWARD_DIALOG_MARKERS))
    except Exception:
        return False


def select_daily_reward(driver, preference=None):
    """选择一个奖励，返回 'clicked' / 'disabled' / 'not-found'

    优先用精确类名 + WebDriver 原生点击（等效真实用户点击），
    类名失效时退回文案定位。
    """
    modules = import_selenium_modules()
    By = modules['By']

    if preference is None:
        preference = os.getenv("REWARD_PREF", "points").strip().lower() or "points"
    want = "抽奖券" if preference == "lottery" else "积分"
    alt = "积分" if preference == "lottery" else "抽奖券"

    try:
        btns = driver.find_elements(By.CSS_SELECTOR, "button.daily-check-in__reward")
    except Exception:
        btns = []

    btns = [b for b in btns if b.is_displayed()]
    enabled = [b for b in btns if b.is_enabled()]

    if btns and not enabled:
        return "disabled"

    if enabled:
        pick = None
        for kw in (want, alt):
            pick = next((b for b in enabled if kw in (b.text or "")), None)
            if pick is not None:
                break
        if pick is None:
            pick = enabled[0]
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", pick)
            time.sleep(0.2)
            try:
                pick.click()
            except Exception:
                driver.execute_script("arguments[0].click();", pick)
            logger.info(f"已点击奖励: [{(pick.text or '').strip()}]（偏好: {preference}）")
            return "clicked"
        except Exception as e:
            logger.warning(f"点击奖励按钮失败: {e}")

    # 类名失效时的文案兜底
    try:
        ret = driver.execute_script(REWARD_CLICK_JS, preference, REWARD_DIALOG_MARKERS)
    except Exception as e:
        logger.warning(f"奖励定位脚本异常: {e}")
        ret = None

    if isinstance(ret, dict) and ret.get("ok"):
        logger.info(f"已点击奖励(文案兜底): [{ret.get('text')}]")
        return "clicked"

    reason = ret.get("reason") if isinstance(ret, dict) else "unknown"
    if reason == "option-disabled":
        return "disabled"
    logger.warning(f"奖励选项定位失败: {reason}")
    return "not-found"


# ---------------- 雨云新版「人机验证」（Cap，cap.js 定制版） ----------------
# 选完奖励后不再弹腾讯图形验证码，而是弹出 div.modal.cap-captcha-dialog，
# 里面是 <cap-widget> 自定义元素，真正的 UI 在它的 Shadow DOM 里：
#   .captcha > .captcha-trigger[role=button] > .checkbox + .label.active
# 点一下 .captcha-trigger 后，组件用 wasm + Web Worker 本地算工作量证明，
# 算完自己回填 token 并重新提交任务，不需要（也无法）用图像识别处理。
CAP_STATE_JS = r"""
const dlg = document.querySelector('.cap-captcha-dialog');
const w = document.querySelector('cap-widget');
if (!dlg && !w) return {present: false};
let state = null, disabled = null, label = '', shadow = false;
if (w && w.shadowRoot) {
    shadow = true;
    const root = w.shadowRoot;
    const cap = root.querySelector('.captcha');
    const trig = root.querySelector('.captcha-trigger');
    state = cap ? cap.getAttribute('data-state') : null;
    disabled = trig ? trig.hasAttribute('disabled') : null;
    const lb = root.querySelector('.label.active') || root.querySelector('.label');
    label = lb ? (lb.textContent || '').trim() : '';
}
const visible = dlg ? dlg.getClientRects().length > 0 : (w ? w.getClientRects().length > 0 : false);
return {present: true, visible: visible, shadow: shadow,
        state: state, disabled: disabled, label: label};
"""

CAP_CLICK_JS = r"""
const w = document.querySelector('cap-widget');
if (!w) return 'no-widget';
if (!w.shadowRoot) return 'no-shadow';
const trig = w.shadowRoot.querySelector('.captcha-trigger');
if (!trig) return 'no-trigger';
if (trig.hasAttribute('disabled')) return 'disabled';
trig.click();
return 'clicked';
"""

# 记录 /user/reward/tasks 的请求与响应，失败时能直接看到服务端为什么拒绝
TASK_LOG_JS = r"""
if (!window.__taskLogInstalled) {
    window.__taskLogInstalled = true;
    window.__taskLog = [];
    const origOpen = XMLHttpRequest.prototype.open;
    const origSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (m, u) {
        this.__url = String(u || '');
        return origOpen.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function (body) {
        try {
            this.addEventListener('load', () => {
                try {
                    if ((this.__url || '').indexOf('/user/reward/tasks') === -1) return;
                    let resp = '';
                    try { resp = String(this.responseText || ''); } catch (e) {}
                    window.__taskLog.push({
                        status: this.status,
                        req: String(body === undefined ? '' : body).slice(0, 200),
                        resp: resp.slice(0, 400)
                    });
                    if (window.__taskLog.length > 6) window.__taskLog.shift();
                } catch (e) {}
            });
        } catch (e) {}
        return origSend.apply(this, arguments);
    };
}
"""


def install_task_logger(driver):
    try:
        driver.execute_script(TASK_LOG_JS)
        return True
    except Exception:
        return False


def dump_task_log(driver):
    """打印最近几次任务提交的请求/响应，用于定位服务端拒绝原因"""
    try:
        logs = driver.execute_script("return window.__taskLog || [];")
    except Exception:
        return
    if not logs:
        logger.warning("未捕获到 /user/reward/tasks 请求（可能还没提交）")
        return
    for i, item in enumerate(logs, 1):
        logger.info(f"任务提交 #{i}: status={item.get('status')} resp={item.get('resp')}")


def get_cap_state(driver):
    try:
        st = driver.execute_script(CAP_STATE_JS)
        return st if isinstance(st, dict) else {"present": False}
    except Exception:
        return {"present": False}


def handle_cap_captcha(driver, timeout=120):
    """点「点击验证」并等它算完，返回 done / closed / failed / timeout

    Cap 是本地算力验证，点完不需要任何输入，等它自己把 token 交回去即可。
    """
    modules = import_selenium_modules()
    By = modules['By']
    ActionChains = modules['ActionChains']

    end_time = time.time() + timeout
    clicks = 0
    last_note = None

    while time.time() < end_time:
        st = get_cap_state(driver)

        if not st.get("present"):
            if clicks:
                logger.info("人机验证弹窗已关闭，等待任务提交结果")
                return "closed"
            time.sleep(0.3)
            continue

        if not st.get("visible"):
            if clicks:
                logger.info("人机验证弹窗正在关闭")
                return "closed"
            time.sleep(0.3)
            continue

        state = st.get("state")
        note = f"{state}/{'disabled' if st.get('disabled') else 'ready'}/{st.get('label')}"
        if note != last_note:
            logger.info(f"人机验证状态: {note}")
            last_note = note

        if state == "done":
            logger.info("人机验证已通过，等待页面提交任务")
            return "done"

        # 正在算工作量证明：等它算完，别再点，重复点击会打断求解
        if state == "verifying":
            time.sleep(0.5)
            continue

        if state in ("error", "invalid") or "出错" in (st.get("label") or ""):
            logger.warning(f"人机验证报错: [{st.get('label')}]，重新点击")

        if st.get("disabled"):
            time.sleep(0.3)
            continue

        if clicks >= 4:
            logger.error("人机验证多次点击仍无进展")
            return "failed"

        # 先制造一点鼠标轨迹：组件会采集 mousemove 做行为校验
        if clicks == 0:
            try:
                widget = driver.find_element(By.CSS_SELECTOR, "cap-widget")
                for dx, dy in ((-30, -10), (-10, 4), (12, -6)):
                    ActionChains(driver).move_to_element_with_offset(widget, dx, dy).perform()
                    time.sleep(0.18)
            except Exception:
                pass

        clicked = driver.execute_script(CAP_CLICK_JS)
        if clicked in ("no-shadow", "no-trigger"):
            # Shadow DOM 读不到时，退化为在组件中心做一次真实鼠标点击
            try:
                widget = driver.find_element(By.CSS_SELECTOR, "cap-widget")
                ActionChains(driver).move_to_element(widget).click().perform()
                clicked = "native-center"
            except Exception as e:
                logger.warning(f"原生点击人机验证失败: {e}")
        clicks += 1
        logger.info(f"已点击人机验证（{clicked}），等待本地计算…")
        time.sleep(2)

    logger.error("人机验证超时，未拿到验证结果")
    return "timeout"


def wait_captcha_or_modal(driver, timeout):
    modules = import_selenium_modules()
    By = modules['By']

    def find_visible_tcaptcha_iframe():
        try:
            iframes = driver.find_elements(By.CSS_SELECTOR, "iframe[id^='tcaptcha_iframe']")
        except Exception:
            return None
        for fr in iframes:
            try:
                if fr.is_displayed() and fr.size.get("width", 0) > 0 and fr.size.get("height", 0) > 0:
                    return fr
            except Exception:
                continue
        return None

    end_time = time.time() + min(timeout, 25)
    last_note = None
    click_tries = 0
    disabled_hits = 0
    max_clicks = 4
    state = "none"

    while time.time() < end_time:
        # 0) 新版「人机验证」（Cap）优先：它盖在奖励弹窗之上，必须先处理
        cap = get_cap_state(driver)
        if cap.get("present") and cap.get("visible"):
            return "cap"

        if find_visible_tcaptcha_iframe():
            return "captcha"

        st = get_daily_reward_state(driver)

        if st and st.get("present"):
            title = st.get("title") or ""
            opts = st.get("options") or []
            note = f"标题[{title}] 说明[{st.get('status')}] 选项{[o.get('text') for o in opts]}"
            if note != last_note:
                logger.info(f"签到卡片状态: {note}")
                last_note = note

            if "已签到" in title:
                return "done"
            if "签到中" in title:
                time.sleep(1)
                continue
            if not opts:
                if "无法领取" in title:
                    logger.warning("当前状态无法领取奖励（任务可能未开放或已领取）")
                    return "unavailable"
                time.sleep(1)
                continue

            if click_tries >= max_clicks:
                logger.error(f"已尝试 {click_tries} 次仍未弹出验证码，卡片HTML片段: {st.get('html', '')[:800]}")
                return "none"

            click_tries += 1
            result = select_daily_reward(driver)
            if result == "disabled":
                disabled_hits += 1
                if disabled_hits in (1, 5, 10):
                    logger.info(f"奖励按钮暂不可点（页面仍在加载或任务未开放），第 {disabled_hits} 次等待")
                click_tries -= 1
                time.sleep(1.2)
                continue
            time.sleep(1.5)
            cap = get_cap_state(driver)
            if cap.get("present") and cap.get("visible"):
                return "cap"
            if find_visible_tcaptcha_iframe():
                return "captcha"
            continue

        # 类名失效时的文案兜底
        if is_reward_dialog_visible(driver):
            if click_tries >= max_clicks:
                return "none"
            click_tries += 1
            if select_daily_reward(driver) == "clicked":
                time.sleep(1.5)
                continue

        # 无奖励卡片时才考虑通用「确认」弹窗（避免误关）
        if click_tries == 0 and dismiss_modal_confirm(driver, timeout):
            return "modal"

        time.sleep(0.5)

    return state


def save_cookies(driver, account_id):
    if not account_id:
        return
    os.makedirs("temp/cookies", exist_ok=True)
    account_hash = hashlib.md5(account_id.encode()).hexdigest()[:16]
    cookie_path = os.path.join("temp", "cookies", f"{account_hash}.json")
    
    try:
        cookies = driver.get_cookies()
        with open(cookie_path, 'w', encoding='utf-8') as f:
            json.dump(cookies, f, ensure_ascii=False)
        logger.info("Cookie 已保存到本地")
    except Exception as e:
        logger.warning(f"保存 Cookie 失败: {e}")

def load_cookies(driver, account_id):
    if not account_id:
        return False
    account_hash = hashlib.md5(account_id.encode()).hexdigest()[:16]
    cookie_path = os.path.join("temp", "cookies", f"{account_hash}.json")
    
    if not os.path.exists(cookie_path):
        logger.info("未找到本地 Cookie，将使用账号密码登录")
        return False
    
    try:
        with open(cookie_path, 'r', encoding='utf-8') as f:
            cookies = json.load(f)
        
        driver.get("https://app.rainyun.com/")
        time.sleep(1)
        
        for cookie in cookies:
            if 'expiry' in cookie:
                cookie['expiry'] = int(cookie['expiry'])
            try:
                driver.add_cookie(cookie)
            except Exception:
                pass
        
        logger.info("已加载本地 Cookie")
        return True
    except Exception as e:
        logger.warning(f"加载 Cookie 失败: {e}")
        return False

def process_captcha(driver, wait):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.wait import WebDriverWait
    from selenium.common.exceptions import TimeoutException
    import ICR
    
    try:
        wait.until(EC.presence_of_element_located((By.ID, "slideBg")))
    except TimeoutException:
        logger.info("未检测到可处理验证码内容，跳过验证码处理")
        return

    download_captcha_img(driver, wait)
    
    positions = ICR.find_part_positions("temp/captcha.jpg", "temp/sprite.jpg", 'template')
    
    if positions:
        logger.info(f"识别到 {len(positions)} 个图案位置")
        
        for i, (x, y) in enumerate(positions):
            logger.info(f"图案 {i + 1} 位于 ({int(x)}, {int(y)})")
            slideBg = wait.until(EC.visibility_of_element_located((By.XPATH, '//*[@id="slideBg"]')))
            style = slideBg.get_attribute("style")
            
            import re
            bg_width = float(re.search(r'width:\s*([\d.]+)px', style).group(1))
            bg_height = float(re.search(r'height:\s*([\d.]+)px', style).group(1))
            
            import cv2
            captcha = cv2.imread("temp/captcha.jpg")
            raw_w, raw_h = captcha.shape[1], captcha.shape[0]
            
            final_x = int(x / raw_w * bg_width - bg_width / 2)
            final_y = int(y / raw_h * bg_height - bg_height / 2)
            
            from selenium.webdriver import ActionChains
            ActionChains(driver).move_to_element_with_offset(slideBg, final_x, final_y).click().perform()
        
        confirm = wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="tcStatus"]/div[2]/div[2]/div/div')))
        logger.info("提交验证码")
        confirm.click()
        time.sleep(5)
        result = wait.until(EC.visibility_of_element_located((By.XPATH, '//*[@id="tcOperation"]')))
        if result.get_attribute("class") == 'tc-opera pointer show-success':
            logger.info("验证码通过")
            return
        else:
            logger.error("验证码未通过，正在重试")
    else:
        logger.error("验证码识别失败，正在重试")
    
    reload = driver.find_element(By.XPATH, '//*[@id="reload"]')
    time.sleep(5)
    reload.click()
    time.sleep(5)
    process_captcha(driver, wait)

def download_captcha_img(driver, wait):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.wait import WebDriverWait
    
    if os.path.exists("temp"):
        for filename in os.listdir("temp"):
            file_path = os.path.join("temp", filename)
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.remove(file_path)
    
    try:
        current_ua = driver.execute_script("return navigator.userAgent;")
    except Exception:
        current_ua = None
    
    slideBg = wait.until(EC.visibility_of_element_located((By.XPATH, '//*[@id="slideBg"]')))
    img1_style = slideBg.get_attribute("style")
    img1_url = get_url_from_style(img1_style)
    logger.info("开始下载验证码图片(1): " + img1_url)
    download_image(img1_url, "captcha.jpg", user_agent=current_ua)
    
    sprite = wait.until(EC.visibility_of_element_located((By.XPATH, '//*[@id="instruction"]/div/img')))
    img2_url = sprite.get_attribute("src")
    logger.info("开始下载验证码图片(2): " + img2_url)
    download_image(img2_url, "sprite.jpg", user_agent=current_ua)

def download_image(url, filename, user_agent=None):
    import requests
    
    os.makedirs("temp", exist_ok=True)
    
    headers = {}
    if user_agent:
        headers['User-Agent'] = user_agent
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            path = os.path.join("temp", filename)
            with open(path, "wb") as f:
                f.write(response.content)
            return True
        else:
            logger.error(f"下载图片失败！状态码: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"下载图片异常: {e}")
        return False

def get_url_from_style(style):
    import re
    return re.search(r'url\(["\']?(.*?)["\']?\)', style).group(1)

EARN_BUTTON_XPATHS = [
    '//*[@id="app"]/div[1]/div[3]/div[2]/div/div/div[2]/div[2]/div/div/div/div[1]/div/div[1]/div/div[1]/div/span[2]/a',
    "//a[contains(normalize-space(.), '领取奖励')]",
    "//button[contains(normalize-space(.), '领取奖励')]",
    "//a[contains(normalize-space(.), '已签到') or contains(normalize-space(.), '明日再来')]",
]

POINTS_XPATHS = [
    '//*[@id="app"]/div[1]/div[3]/div[2]/div/div/div[2]/div[1]/div[1]/div/p/div/h3',
]


def find_daily_checkin_entry(driver):
    """新版页面：每日签到任务卡片的头部按钮，点它才会弹出「选择今日奖励」弹窗"""
    modules = import_selenium_modules()
    By = modules['By']
    selectors = [
        "button.card-header.daily-check-in-task",
        ".daily-check-in-task",
    ]
    for sel in selectors:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, sel)
        except Exception:
            continue
        for el in els:
            try:
                if el.is_displayed():
                    return el
            except Exception:
                continue
    return None


def find_earn_button(driver):
    """定位签到按钮：优先按文案定位（抗页面结构变化），最后用原有绝对 XPath 兜底"""
    modules = import_selenium_modules()
    By = modules['By']

    for kw in ("领取奖励", "立即签到", "已签到", "明日再来"):
        try:
            cands = driver.find_elements(
                By.XPATH,
                f"//*[self::a or self::button or self::span][contains(normalize-space(.), '{kw}')]")
        except Exception:
            continue
        best, best_len = None, 10 ** 6
        for el in cands:
            try:
                if not el.is_displayed():
                    continue
                t = (el.text or "").strip()
                if not t or len(t) > 20:
                    continue
                if len(t) < best_len:
                    best, best_len = el, len(t)
            except Exception:
                continue
        if best is not None:
            return best

    for xp in EARN_BUTTON_XPATHS:
        try:
            el = driver.find_element(By.XPATH, xp)
            if el.is_displayed():
                return el
        except Exception:
            continue
    return None


def read_points(driver):
    """读取当前积分，读不到返回 None（不再让签到流程因为取积分失败而整体失败）"""
    modules = import_selenium_modules()
    By = modules['By']
    for xp in POINTS_XPATHS:
        try:
            raw = driver.find_element(By.XPATH, xp).get_attribute("textContent") or ""
            nums = re.findall(r'\d+', raw)
            if nums:
                return int(''.join(nums))
        except Exception:
            continue
    return None


def verify_signin_result(driver, points_before=None, timeout=12):
    """校验签到是否真的成功，避免「验证码没弹出来也报成功」的假成功

    返回 (是否成功, 依据说明)
    """
    modules = import_selenium_modules()
    By = modules['By']

    end_time = time.time() + timeout
    while time.time() < end_time:
        # 1) 新版签到卡片状态最可靠：标题「今日已签到」或副标题「已领取 X，明天再来」
        st = get_daily_reward_state(driver)
        if st and st.get("present"):
            title = st.get("title") or ""
            status = st.get("status") or ""
            if "已签到" in title or "已领取" in status:
                return True, f"卡片状态[{title} / {status}]"

        # 2) 签到卡片头部徽标变「已完成」，或按钮文案变化
        try:
            entry = find_daily_checkin_entry(driver)
            if entry is not None:
                t = "".join((entry.text or "").split())
                if "已完成" in t:
                    return True, f"签到卡片显示[{t}]"
        except Exception:
            pass

        try:
            btn = find_earn_button(driver)
            if btn is not None:
                txt = (btn.text or "").strip()
                if any(k in txt for k in ("已签到", "明日再来", "已领取")):
                    return True, f"按钮文案变为[{txt}]"
        except Exception:
            pass

        # 3) 页面出现成功提示
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text or ""
            for kw in ("签到成功", "领取成功"):
                if kw in body_text:
                    return True, f"页面出现[{kw}]"
        except Exception:
            pass

        # 4) 积分增加
        points_now = read_points(driver)
        if points_before is not None and points_now is not None and points_now > points_before:
            return True, f"积分 {points_before} -> {points_now}"

        time.sleep(1)

    return False, "未检测到签到成功标志（可能未选到奖励或验证码未通过）"


def dump_debug_artifacts(driver, tag="checkin"):
    """DEBUG=true 时保存截图和页面源码，便于定位新版 DOM"""
    try:
        os.makedirs("temp", exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S")
        png = os.path.join("temp", f"debug-{tag}-{ts}.png")
        html = os.path.join("temp", f"debug-{tag}-{ts}.html")
        driver.save_screenshot(png)
        with open(html, "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        logger.info(f"调试文件已保存: {png} / {html}")
    except Exception as e:
        logger.debug(f"保存调试文件失败: {e}")


def run_checkin(account_user=None, account_pwd=None):
    modules = import_selenium_modules()
    webdriver = modules['webdriver']
    ActionChains = modules['ActionChains']
    By = modules['By']
    EC = modules['EC']
    WebDriverWait = modules['WebDriverWait']
    TimeoutException = modules['TimeoutException']
    
    current_user = account_user or user
    current_pwd = account_pwd or pwd
    driver = None
    retry_stats = {'count': 0}

    masked_user = f"{current_user[:3]}***{current_user[-3:] if len(current_user) > 6 else current_user}"
    
    class PrefixAdapter(logging.LoggerAdapter):
        def process(self, msg, kwargs):
            return '[%s] %s' % (self.extra['prefix'], msg), kwargs

    logger_adapter = PrefixAdapter(logger, {'prefix': masked_user})
    
    try:
        logger_adapter.info(f"开始执行签到任务...")
        
        logger_adapter.info("初始化 Selenium（账号专属配置）")
        driver = init_selenium(current_user)
        
        with open("stealth.min.js", mode="r") as f:
            js = f.read()
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": js})
        
        fingerprint_js = generate_fingerprint_script(current_user)
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": fingerprint_js})
        logger_adapter.info("已注入浏览器指纹脚本（账号专属指纹）")
        
        wait = WebDriverWait(driver, timeout)
        
        load_cookies(driver, current_user)
        logger_adapter.info("正在跳转积分页...")
        driver.get("https://app.rainyun.com/account/reward/earn")
        time.sleep(3)
        
        if "/auth/login" in driver.current_url:
            logger_adapter.info("Cookie 已失效，使用账号密码登录")
            
            try:
                username = wait.until(EC.visibility_of_element_located((By.NAME, 'login-field')))
                password = wait.until(EC.visibility_of_element_located((By.NAME, 'login-password')))
                login_button = wait.until(EC.visibility_of_element_located((By.XPATH,
                    '//*[@id="app"]/div[1]/div[1]/div/div[2]/fade/div/div/span/form/button')))
                username.send_keys(current_user)
                password.send_keys(current_pwd)
                login_button.click()
            except TimeoutException:
                logger_adapter.error("页面加载超时")
                return {
                    'status': False, 'msg': '页面加载超时', 'points': 0,
                    'username': masked_user,
                    'retries': retry_stats['count']
                }
            
            # 登录可能触发腾讯图形验证码，也可能触发新版 Cap 人机验证
            cap_handled = False
            probe_end = time.time() + 8
            while time.time() < probe_end:
                st = get_cap_state(driver)
                if st.get("present") and st.get("visible"):
                    logger_adapter.warning("触发人机验证（Cap）")
                    cap_result = handle_cap_captcha(driver, timeout=150)
                    logger_adapter.info(f"人机验证处理结果: {cap_result}")
                    cap_handled = True
                    break
                try:
                    if driver.find_elements(By.ID, 'tcaptcha_iframe_dy'):
                        break
                except Exception:
                    pass
                time.sleep(0.4)

            if not cap_handled:
                try:
                    wait.until(EC.visibility_of_element_located((By.ID, 'tcaptcha_iframe_dy')))
                    logger_adapter.warning("触发图形验证码！")
                    driver.switch_to.frame("tcaptcha_iframe_dy")
                    process_captcha(driver, wait)
                except TimeoutException:
                    logger_adapter.info("未触发验证码")
            
            time.sleep(5)
            driver.switch_to.default_content()
            dismiss_modal_confirm(driver, timeout)
            
            if "/dashboard" in driver.current_url or "/account" in driver.current_url:
                logger_adapter.info("登录成功！")
                save_cookies(driver, current_user)
                driver.get("https://app.rainyun.com/account/reward/earn")
                time.sleep(2)
            else:
                logger_adapter.error(f"登录失败，当前页面: {driver.current_url}")
                return {
                    'status': False, 'msg': '登录失败', 'points': 0,
                    'username': masked_user,
                    'retries': retry_stats['count']
                }
        else:
            logger_adapter.info("Cookie 有效，免密登录成功！")
        
        if "/account/reward/earn" not in driver.current_url:
            driver.get("https://app.rainyun.com/account/reward/earn")

        driver.implicitly_wait(5)
        time.sleep(1)
        dismiss_modal_confirm(driver, timeout)
        dismiss_modal_confirm(driver, timeout)

        points_before = read_points(driver)

        # 记录任务提交的请求/响应，失败时能直接看到服务端返回什么
        install_task_logger(driver)

        # 新版签到入口：任务卡片头部按钮，点开才是「选择今日奖励」弹窗
        # （任务列表里那个「领取奖励」badge 走的是旧 doneTask 逻辑，不带 reward 参数，点了不会出选择框）
        entry = find_daily_checkin_entry(driver)
        state = None

        if entry is not None:
            logger_adapter.info("检测到新版签到卡片，打开奖励选择弹窗")
            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", entry)
                time.sleep(0.3)
                entry.click()
            except Exception:
                driver.execute_script("arguments[0].click();", entry)
            state = wait_captcha_or_modal(driver, timeout)
        else:
            earn = find_earn_button(driver)
            if earn is None:
                logger_adapter.error("未找到签到入口，页面结构可能已变化")
                if debug:
                    dump_debug_artifacts(driver, "no-earn-button")
                return {
                    'status': False, 'msg': '未找到签到入口', 'points': 0,
                    'username': masked_user,
                    'retries': retry_stats['count']
                }

            btn_text = (earn.text or "").strip()
            logger_adapter.info(f"签到按钮文字: [{btn_text}]")

            # 兼容「领取奖励 / 签到」等多种文案，排除「已签到」这类已完成状态
            claimable = ("领取" in btn_text) or ("签到" in btn_text and "已" not in btn_text)

            if claimable:
                logger_adapter.info("点击签到/领取奖励")
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", earn)
                    time.sleep(0.3)
                    earn.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", earn)
                state = wait_captcha_or_modal(driver, timeout)
            else:
                logger_adapter.info(f"今日已签到（按钮显示: {btn_text}）")
                state = "done"

        logger_adapter.info(f"签到后页面状态: {state}")

        if state == "cap":
            logger_adapter.info("检测到「人机验证」（Cap），点击验证等待本地计算")
            cap_result = handle_cap_captcha(driver, timeout=150)
            logger_adapter.info(f"人机验证处理结果: {cap_result}")
            time.sleep(2)
        elif state == "captcha":
            logger_adapter.info("处理验证码")
            try:
                captcha_iframe = wait.until(
                    EC.visibility_of_element_located((By.CSS_SELECTOR, "iframe[id^='tcaptcha_iframe']")))
                driver.switch_to.frame(captcha_iframe)
                process_captcha(driver, wait)
            finally:
                driver.switch_to.default_content()
            driver.implicitly_wait(5)
        elif state in ("done", "unavailable"):
            logger_adapter.info(f"无需领取（{state}），跳过")
        elif state == "none":
            logger_adapter.warning("点击后既没有弹出验证码也没有完成领取，请查看上方卡片状态日志")

        time.sleep(3)
        if debug:
            dump_debug_artifacts(driver, "after-checkin")

        if state == "done":
            ok, evidence = True, "卡片显示今日已签到"
        else:
            ok, evidence = verify_signin_result(
                driver, points_before, timeout=25 if state == "cap" else 12)
        if not ok:
            logger_adapter.error(f"签到结果校验失败: {evidence}")
            dump_task_log(driver)
            return {
                'status': False, 'msg': f'签到未生效: {evidence}', 'points': 0,
                'username': masked_user,
                'retries': retry_stats['count']
            }
        logger_adapter.info(f"签到结果校验通过: {evidence}")

        current_points = read_points(driver)
        if current_points is None:
            logger_adapter.warning("未能读取积分，按 0 处理")
            current_points = 0
        logger_adapter.info(f"当前剩余积分: {current_points} | 约为 {current_points / 2000:.2f} 元")
        logger_adapter.info("签到任务执行成功！")
        return {
            'status': True,
            'msg': '签到成功',
            'points': current_points,
            'username': masked_user,
            'retries': retry_stats['count']
        }
            
    except Exception as e:
        logger_adapter.error(f"签到任务执行失败: {e}")
        import traceback
        logger_adapter.error(f"详细错误信息: {traceback.format_exc()}")
        return {
            'status': False,
            'msg': f'执行异常: {str(e)[:50]}...',
            'points': 0,
            'username': masked_user,
            'retries': retry_stats['count']
        }
    finally:
        if driver is not None:
            try:
                logger_adapter.info("正在关闭 WebDriver...")
                try:
                    driver.quit()
                    logger_adapter.info("WebDriver 已安全关闭")
                except Exception as e:
                    logger_adapter.error(f"关闭 WebDriver 时出错: {e}")
                
                time.sleep(1)
                
                try:
                    if hasattr(driver, 'service') and driver.service.process:
                        process = driver.service.process
                        pid = process.pid
                        
                        if os.name == 'posix' and pid:
                            try:
                                subprocess.run(['pkill', '-9', '-P', str(pid)], stderr=subprocess.DEVNULL)
                            except Exception:
                                pass

                        if process.poll() is None:
                            process.terminate()
                            try:
                                process.wait(timeout=2)
                            except subprocess.TimeoutExpired:
                                process.kill()
                                process.wait()
                            logger_adapter.info(f"已终止 ChromeDriver 进程 (PID: {pid})")
                except Exception as e:
                    logger_adapter.debug(f"清理 ChromeDriver 进程时出错: {e}")
                        
            except Exception as e:
                logger_adapter.error(f"WebDriver 清理过程出现异常: {e}")
        
        try:
            unload_selenium_modules()
        except:
            pass

def parse_accounts():
    usernames_raw = os.getenv("RAINYUN_USER", "").replace("\r\n", "\n").replace("\r", "\n")
    passwords_raw = os.getenv("RAINYUN_PASS", "").replace("\r\n", "\n").replace("\r", "\n")
    
    usernames = [u for u in usernames_raw.split("\n") if u.strip()]
    passwords = [p for p in passwords_raw.split("\n") if p.strip()]
    
    if len(usernames) != len(passwords):
        logger.warning("用户名和密码数量不匹配，只使用匹配的部分")
        min_len = min(len(usernames), len(passwords))
        usernames = usernames[:min_len]
        passwords = passwords[:min_len]
    
    accounts = [(u.strip(), p.strip()) for u, p in zip(usernames, passwords) if u.strip() and p.strip()]
    
    if not accounts:
        single_user = os.getenv("RAINYUN_USER", "username")
        single_pwd = os.getenv("RAINYUN_PASS", "password")
        accounts = [(single_user, single_pwd)]
    
    logger.info(f"检测到 {len(accounts)} 个账号")
    for i, (username, _) in enumerate(accounts, 1):
        masked_user = f"{username[:3]}***{username[-3:] if len(username) > 6 else username}"
        logger.info(f"账号 {i}: {masked_user}")
    
    return accounts

def run_all_accounts():
    import concurrent.futures

    max_retries = int(os.getenv("CHECKIN_MAX_RETRIES", "2"))
    max_workers = int(os.getenv("MAX_WORKERS", "3"))
    stagger_delay = int(os.getenv("MAX_DELAY", "15"))
    
    accounts = parse_accounts()
    results = {}
    
    for i, (username, password) in enumerate(accounts):
        results[username] = {
            'password': password,
            'result': None,
            'retry_count': 0,
            'index': i + 1
        }
    
    pending_accounts = list(accounts)
    current_attempt = 0
    
    while pending_accounts and current_attempt <= max_retries:
        if current_attempt == 0:
            logger.info(f"========== 开始执行签到任务（共 {len(pending_accounts)} 个账号，并发数: {max_workers}） ==========")
        else:
            logger.info(f"========== 第 {current_attempt} 次重试（共 {len(pending_accounts)} 个失败账号） ==========")
        
        failed_accounts = []
        future_to_account = {}
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            for i, (username, password) in enumerate(pending_accounts):
                if i > 0 and stagger_delay > 0:
                     lower_bound = 5
                     upper_bound = max(5, stagger_delay)
                     actual_delay = random.randint(lower_bound, upper_bound)
                     logger.info(f"随机等待 {actual_delay} 秒后启动下一个账号任务...")
                     time.sleep(actual_delay)
                
                account_idx = results[username]['index']
                retry_info = f"（第 {results[username]['retry_count'] + 1} 次尝试）" if results[username]['retry_count'] > 0 else ""
                logger.info(f"========== 启动账号 {account_idx}/{len(accounts)} {retry_info} ==========")
                
                future = executor.submit(run_checkin, username, password)
                future_to_account[future] = username

            for future in concurrent.futures.as_completed(future_to_account):
                username = future_to_account[future]
                account_idx = results[username]['index']
                
                try:
                    result = future.result()
                    results[username]['result'] = result
                    
                    if result['status']:
                        logger.info(f"✅ 账号 {account_idx} 签到成功")
                    else:
                        logger.error(f"❌ 账号 {account_idx} 签到失败: {result['msg']}")
                        results[username]['retry_count'] += 1
                        if results[username]['retry_count'] <= max_retries:
                            failed_accounts.append((username, results[username]['password']))
                except Exception as e:
                    logger.error(f"❌ 账号 {account_idx} 执行异常: {e}")
                    results[username]['retry_count'] += 1
                    if results[username]['retry_count'] <= max_retries:
                        failed_accounts.append((username, results[username]['password']))

        pending_accounts = failed_accounts
        current_attempt += 1
        
        if pending_accounts:
            retry_wait = 60
            logger.info(f"等待 {retry_wait} 秒后开始重试 {len(pending_accounts)} 个失败账号...")
            time.sleep(retry_wait)
    
    final_results = [results[username]['result'] for username, _ in accounts]
    success_count = len([r for r in final_results if r and r['status']])
    
    retry_accounts = [(username, results[username]['retry_count']) for username, _ in accounts if results[username]['retry_count'] > 0]
    if retry_accounts:
        logger.info(f"重试统计: {len(retry_accounts)} 个账号进行了重试")
        for username, count in retry_accounts:
            masked_user = f"{username[:3]}***{username[-3:] if len(username) > 6 else username}"
            final_status = "成功" if results[username]['result'] and results[username]['result']['status'] else "失败"
            logger.info(f"  - {masked_user}: 重试 {count} 次, 最终{final_status}")
    
    failed_count = len(accounts) - success_count
    notify_only_failure = os.getenv("NOTIFY_ONLY_FAILURE", "false").lower() == "true"
    
    if accounts:
        if notify_only_failure and failed_count == 0:
            logger.info("所有账号签到成功，跳过推送通知（NOTIFY_ONLY_FAILURE=true）")
        else:
            try:
                import notify
                logger.info("正在发送通知...")
                
                notification_title = f"雨云签到: {success_count}/{len(accounts)} 成功"
                notification_content = f"雨云自动签到结果汇总：\n\n总账户数: {len(accounts)}\n成功账户数: {success_count}\n失败账户数: {failed_count}\n\n详细结果：\n"
                
                for i, result in enumerate(final_results, 1):
                    if result:
                        if result['status']:
                            notification_content += f"\n{i}. {result['username']}: ✅ 成功 - 积分 {result['points']}"
                        else:
                            notification_content += f"\n{i}. {result['username']}: ❌ 失败 - {result['msg']}"
                
                notify.send(notification_title, notification_content)
            except Exception as e:
                logger.warning(f"发送通知失败: {e}")
    
    logger.info("任务完成，执行最终清理...")
    cleanup_zombie_processes()
    
    return success_count > 0


if __name__ == "__main__":
    timeout = int(os.getenv("TIMEOUT", "15000")) // 1000
    max_delay = int(os.getenv("MAX_DELAY", "5"))
    debug = os.getenv("DEBUG", "false").lower() == "true"
    linux = os.getenv("LINUX_MODE", "true").lower() == "true" or os.path.exists("/.dockerenv")
    
    user = os.getenv("RAINYUN_USER", "username").split("|")[0]
    pwd = os.getenv("RAINYUN_PASS", "password").split("|")[0]
    
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

    ver = "2.7 (Cap 人机验证)"
    logger.info("------------------------------------------------------------------")
    logger.info(f"雨云自动签到工作流 v{ver}")
    logger.info("------------------------------------------------------------------")
    
    setup_sigchld_handler()
    cleanup_zombie_processes()
    
    run_all_accounts()
