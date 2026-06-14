import time
from datetime import datetime

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


def _build_driver() -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=en-US")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def scrape(video_id: str, max_comments: int = 200) -> tuple[dict, list[dict]]:
    url = f"https://www.youtube.com/watch?v={video_id}"
    driver = _build_driver()
    try:
        driver.get(url)
        # Accept cookies if prompted
        try:
            WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, '//button[@aria-label="Accept all"]'))
            ).click()
        except Exception:
            pass

        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "h1.ytd-video-primary-info-renderer"))
        )

        video_data = _extract_video_meta(driver)
        comments = _scroll_and_collect(driver, max_comments)
        return video_data, comments
    finally:
        driver.quit()


def _extract_video_meta(driver: webdriver.Chrome) -> dict:
    soup = BeautifulSoup(driver.page_source, "html.parser")
    title = driver.title.replace(" - YouTube", "").strip()
    channel_el = soup.select_one("ytd-channel-name yt-formatted-string")
    return {
        "title": title,
        "description": "",
        "channel": channel_el.get_text(strip=True) if channel_el else "",
        "thumbnail_url": f"https://img.youtube.com/vi/{driver.current_url.split('v=')[-1]}/hqdefault.jpg",
        "view_count": 0,
        "like_count": 0,
        "comment_count": 0,
    }


def _scroll_and_collect(driver: webdriver.Chrome, max_comments: int) -> list[dict]:
    # Scroll to comments section
    driver.execute_script("window.scrollTo(0, 600);")
    time.sleep(2)

    collected: list[dict] = []
    last_count = 0
    stall_rounds = 0

    while len(collected) < max_comments and stall_rounds < 5:
        driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight);")
        time.sleep(2)

        soup = BeautifulSoup(driver.page_source, "html.parser")
        comment_els = soup.select("ytd-comment-thread-renderer")

        for el in comment_els[last_count:]:
            author_el = el.select_one("#author-text span")
            text_el = el.select_one("#content-text")
            if not text_el:
                continue
            collected.append({
                "yt_comment_id": None,
                "author": author_el.get_text(strip=True) if author_el else "",
                "text": text_el.get_text(strip=True),
                "like_count": 0,
                "published_at": None,
            })
            if len(collected) >= max_comments:
                break

        if len(collected) == last_count:
            stall_rounds += 1
        else:
            stall_rounds = 0
            last_count = len(collected)

    return collected
