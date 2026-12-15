"""
Vision Reader - 通过 chat.qwen.ai 上传图片获取 AI 描述
用于 Claude Code 无法直接读取图片时的降级方案

原理：读取图片文件 → base64 编码 → JS 模拟剪贴板粘贴到 textarea → 发送 prompt → 获取回复

支持浏览器：Chrome / Edge（自动检测）

用法：
    python vision_reader.py <图片路径> [提示词]
"""
import time
import sys
import os
import base64
import subprocess
import re

# Windows 下强制 stdout/stderr 使用 UTF-8，防止中文输出乱码
if sys.platform == 'win32':
    import io
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'buffer'):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')


# ============================================================
# 浏览器检测
# ============================================================

def _get_version_from_registry(key_path, value_name):
    """从 Windows 注册表读取版本号"""
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path)
        version = winreg.QueryValueEx(key, value_name)[0]
        ver = re.search(r'(\d+)\.', version)
        if ver:
            return int(ver.group(1))
    except:
        pass
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path)
        version = winreg.QueryValueEx(key, value_name)[0]
        ver = re.search(r'(\d+)\.', version)
        if ver:
            return int(ver.group(1))
    except:
        pass
    return 0


def get_chrome_version():
    """检测 Chrome 版本（注册表 + 文件路径）"""
    # 优先从注册表读取（不依赖 chrome.exe 进程）
    ver = _get_version_from_registry(
        r'Software\Google\Chrome\BLBeacon', 'version')
    if ver:
        paths = [
            'C:/Program Files/Google/Chrome/Application/chrome.exe',
            'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
        ]
        for p in paths:
            if os.path.exists(p):
                return p, ver
    return None, 0


def get_edge_version():
    """检测 Edge 版本（注册表 + 文件路径）"""
    ver = _get_version_from_registry(
        r'Software\Microsoft\Edge\BLBeacon', 'version')
    if ver:
        paths = [
            'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
            'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
        ]
        for p in paths:
            if os.path.exists(p):
                return p, ver
    return None, 0


def detect_browser():
    """检测可用的浏览器，优先 Chrome"""
    chrome_path, chrome_ver = get_chrome_version()
    if chrome_path:
        return 'chrome', chrome_path, chrome_ver

    edge_path, edge_ver = get_edge_version()
    if edge_path:
        return 'edge', edge_path, edge_ver

    return None, None, 0


# ============================================================
# 创建浏览器驱动
# ============================================================

def create_edge_driver(binary_path):
    """创建 Edge WebDriver"""
    from selenium import webdriver
    from selenium.webdriver.edge.service import Service
    from webdriver_manager.microsoft import EdgeChromiumDriverManager

    options = webdriver.EdgeOptions()
    options.binary_location = binary_path
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--headless=new')
    options.add_argument('--disable-gpu')
    options.add_argument('--log-level=3')

    service = Service(EdgeChromiumDriverManager().install())
    driver = webdriver.Edge(service=service, options=options)
    driver.set_page_load_timeout(60)
    return driver


def create_chrome_driver(binary_path, version):
    """创建 Chrome WebDriver（使用 undetected_chromedriver 绕过 WAF）"""
    import undetected_chromedriver as uc

    options = uc.ChromeOptions()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--headless=new')
    options.add_argument('--disable-gpu')
    options.add_argument('--log-level=3')
    if binary_path:
        options.binary_location = binary_path

    driver = uc.Chrome(options=options, version_main=version if version else 0)
    driver.set_page_load_timeout(60)
    return driver


def create_driver():
    """创建可用的浏览器驱动"""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys

    browser, binary_path, version = detect_browser()
    if not browser:
        raise RuntimeError("未检测到 Chrome 或 Edge 浏览器")

    print(f"[vision_reader] 使用浏览器: {browser} (v{version})")

    if browser == 'chrome':
        return create_chrome_driver(binary_path, version)

    # Edge fallback
    try:
        return create_edge_driver(binary_path)
    except Exception as e:
        print(f"[vision_reader] Edge 启动失败 ({e})")
        chrome_path, chrome_ver = get_chrome_version()
        if chrome_path:
            return create_chrome_driver(chrome_path, chrome_ver)
        raise


# ============================================================
# 核心功能
# ============================================================

def read_image(image_path, prompt="请详细描述这张图片中的内容"):
    """
    通过 chat.qwen.ai 识别图片

    Args:
        image_path: 图片文件路径
        prompt: 提示词

    Returns:
        str: AI 返回的图片描述
    """
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys

    if not os.path.exists(image_path):
        return f"错误: 文件不存在 - {image_path}"

    driver = create_driver()

    try:
        driver.get('https://chat.qwen.ai/')
        time.sleep(6)

        # 读取图片并 base64 编码
        with open(image_path, 'rb') as f:
            img_data = f.read()
        img_b64 = base64.b64encode(img_data).decode('utf-8')

        _, ext = os.path.splitext(image_path)
        mime_map = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                     '.gif': 'image/gif', '.bmp': 'image/bmp', '.webp': 'image/webp'}
        mime_type = mime_map.get(ext.lower(), 'image/png')

        file_name = os.path.basename(image_path)

        # 通过 JS 模拟粘贴图片到 textarea
        driver.execute_script(f"""
        const b64Data = arguments[0];
        const mimeType = '{mime_type}';
        const byteChars = atob(b64Data);
        const byteArrays = [];
        for (let offset = 0; offset < byteChars.length; offset += 512) {{
            const slice = byteChars.slice(offset, offset + 512);
            const byteNumbers = new Array(slice.length);
            for (let i = 0; i < slice.length; i++) {{
                byteNumbers[i] = slice.charCodeAt(i);
            }}
            byteArrays.push(new Uint8Array(byteNumbers));
        }}
        const blob = new Blob(byteArrays, {{ type: mimeType }});
        const dt = new DataTransfer();
        dt.items.add(new File([blob], '{file_name}', {{ type: mimeType }}));
        const ta = document.querySelector('textarea');
        ta.focus();
        const pasteEvent = new ClipboardEvent('paste', {{
            clipboardData: dt,
            bubbles: true,
            cancelable: true
        }});
        ta.dispatchEvent(pasteEvent);
        """, img_b64)
        time.sleep(3)

        # 发送提示词
        textarea = driver.find_element(By.TAG_NAME, 'textarea')
        textarea.send_keys(prompt)
        textarea.send_keys(Keys.RETURN)

        # 轮询等待回复（每 2 秒检查，收到即止）
        known_texts = set()
        response_parts = []

        for i in range(90):
            time.sleep(2)
            try:
                body = driver.find_element(By.TAG_NAME, 'body').text
                current_lines = set(l.strip() for l in body.split('\n')
                                     if l.strip() and len(l.strip()) > 10)
                new_lines = current_lines - known_texts

                for line in new_lines:
                    skip_keywords = ['登录', '注册', '协议', 'Qwen',
                                     '可能不准确', '人工生成']
                    if any(kw in line for kw in skip_keywords):
                        continue
                    try:
                        decoded = line.encode('latin1').decode('utf-8')
                    except Exception:
                        decoded = line
                    response_parts.append(decoded)

                # 如果收到足够长的回复，再等一小会儿确保完整后结束
                combined = ''.join(response_parts)
                if len(combined) > 100:
                    time.sleep(3)
                    body2 = driver.find_element(By.TAG_NAME, 'body').text
                    if len(body2) == len(body):
                        break

                known_texts.update(current_lines)

            except Exception:
                pass

        result = '\n'.join(response_parts)

        # 尝试修正编码
        if any('�' in c or (ord(c) > 127 and c.isalpha() == False
               and not any('一' <= c <= '鿿' for c in result[:100]))
               for c in result[:200]):
            try:
                result = result.encode('latin1').decode('utf-8')
            except Exception:
                pass

        return result.strip() or '未能获取到图片描述'

    finally:
        driver.quit()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python vision_reader.py <图片路径> [提示词]")
        sys.exit(1)

    img_path = sys.argv[1]
    prompt = sys.argv[2] if len(sys.argv) > 2 else "请详细描述这张图片中的内容"

    if not os.path.exists(img_path):
        print(f"错误: 文件不存在 - {img_path}")
        sys.exit(1)

    t0 = time.time()
    result = read_image(img_path, prompt)
    elapsed = time.time() - t0

    print("\n" + "=" * 60)
    print(f"图片描述结果 (耗时 {elapsed:.0f}秒):")
    print("=" * 60)
    print(result)
