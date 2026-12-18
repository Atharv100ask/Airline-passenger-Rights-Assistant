"""Visit the demo page in a headless browser, so Streamlit Community Cloud counts a visitor.

If the app is asleep, click the wake-up button. Then wait until the app itself has loaded.
Exits with an error if it hasn't, so a failed visit shows up as a failed workflow run.

    python scripts/keep_awake.py [URL]     (default: the live demo)

Needs: pip install playwright && python -m playwright install --with-deps --only-shell chromium
"""

import sys
import time

from playwright.sync_api import sync_playwright

URL = "https://flyer-rights.streamlit.app/"
WAKE_BUTTON = "Yes, get this app back up!"
APP_TITLE = "Airline Passenger Rights Assistant"
LOAD_WAIT = 180  # seconds to wait for the app to load; waking can take a minute or two


def app_loaded(page):
    """True once the app's title is on the page. On streamlit.app the app runs in a frame,
    so look in every frame, not just the top page."""
    for frame in page.frames:
        try:
            if frame.get_by_role("heading", name=APP_TITLE).count():
                return True
        except Exception:  # a frame can go away while it's being checked
            pass
    return False


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else URL
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)

        wake = page.get_by_role("button", name=WAKE_BUTTON)
        try:
            wake.wait_for(state="visible", timeout=15_000)
        except Exception:
            print("The app was awake.")
        else:
            print("The app was asleep: clicking the wake-up button.")
            wake.click()

        deadline = time.time() + LOAD_WAIT
        while time.time() < deadline:
            if app_loaded(page):
                print("The app has loaded.")
                browser.close()
                return
            page.wait_for_timeout(5_000)
        browser.close()
    sys.exit(f"The app didn't load within {LOAD_WAIT} seconds: {url}")


if __name__ == "__main__":
    main()
