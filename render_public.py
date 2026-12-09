"""Small opt-in browser budget for public JavaScript albi."""
from pathlib import Path
from shutil import which
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit


class BrowserBudget:
    def __init__(self, maximum):
        self.remaining = maximum
        self.lock = Lock()

    def take(self):
        with self.lock:
            if self.remaining <= 0:
                return False
            self.remaining -= 1
            return True


def render_public(url, user_agent, reserve_request):
    from playwright.sync_api import Error, sync_playwright

    origin = urlsplit(url).netloc
    ends = monotonic() + 16
    with sync_playwright() as playwright:
        executable=None
        if not Path(playwright.chromium.executable_path).exists():
            executable=which('chromium') or which('google-chrome')
        with playwright.chromium.launch(headless=True, executable_path=executable, timeout=8000) as browser:
            context = browser.new_context(user_agent=user_agent, service_workers='block', accept_downloads=False)

            def handle(route):
                request = route.request
                parsed = urlsplit(request.url)
                if (request.method != 'GET' or parsed.scheme != 'https' or parsed.netloc != origin
                        or request.resource_type not in ('document','script','xhr','fetch')
                        or monotonic() >= ends or not reserve_request(request.url)):
                    route.abort()
                    return
                try:
                    response = route.fetch(max_redirects=0, timeout=3500)
                    if 300 <= response.status < 400:
                        route.abort()
                    else:
                        route.fulfill(response=response)
                except Error:
                    route.abort()

            context.route('**/*', handle)
            page = context.new_page()
            try:
                response = page.goto(url, wait_until='domcontentloaded', timeout=14000)
                if not response or not response.ok:
                    return ''
                page.wait_for_timeout(900)
                return page.content()
            finally:
                context.close()
