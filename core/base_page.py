from __future__ import annotations

from pathlib import Path
from typing import Any, Pattern

from playwright.sync_api import Dialog, Download, FrameLocator, Locator, Page, expect

from config.settings import DOWNLOAD_DIR, SCREENSHOT_DIR
from utils.logger import get_logger

logger = get_logger(__name__)


class BasePage:
    """公共页面基类，统一封装 Playwright 常用操作。"""

    def __init__(self, page: Page):
        self.page = page

    def goto(self, url: str, wait_until: str = "load") -> None:
        logger.info("Goto: %s", url)
        self.page.goto(url, wait_until=wait_until)

    def locator(self, selector: str) -> Locator:
        return self.page.locator(selector)

    def click(self, selector: str, timeout: float | None = None) -> None:
        logger.info("Click: %s", selector)
        self.locator(selector).click(timeout=timeout)

    def double_click(self, selector: str) -> None:
        logger.info("Double click: %s", selector)
        self.locator(selector).dblclick()

    def fill(self, selector: str, value: str, clear_first: bool = True) -> None:
        logger.info("Fill: %s", selector)
        target = self.locator(selector)
        if clear_first:
            # 部分输入框会保留旧值，默认先清空可避免输入内容叠加。
            target.clear()
        target.fill(value)

    def type_text(self, selector: str, value: str, delay: float = 50) -> None:
        logger.info("Type text: %s", selector)
        self.locator(selector).type(value, delay=delay)

    def press(self, selector: str, key: str) -> None:
        logger.info("Press %s on %s", key, selector)
        self.locator(selector).press(key)

    def get_text(self, selector: str) -> str:
        return self.locator(selector).inner_text().strip()

    def get_attribute(self, selector: str, name: str) -> str | None:
        return self.locator(selector).get_attribute(name)

    def wait_for_visible(self, selector: str, timeout: float | None = None) -> None:
        self.locator(selector).wait_for(state="visible", timeout=timeout)

    def wait_for_hidden(self, selector: str, timeout: float | None = None) -> None:
        self.locator(selector).wait_for(state="hidden", timeout=timeout)

    def wait_for_url(self, url: str | Pattern[str], timeout: float | None = None) -> None:
        self.page.wait_for_url(url, timeout=timeout)

    def wait_for_load_state(self, state: str = "networkidle") -> None:
        self.page.wait_for_load_state(state)

    def screenshot(self, name: str, full_page: bool = True) -> Path:
        path = SCREENSHOT_DIR / f"{name}.png"
        self.page.screenshot(path=str(path), full_page=full_page)
        logger.info("Screenshot saved: %s", path)
        return path

    def assert_visible(self, selector: str) -> None:
        expect(self.locator(selector)).to_be_visible()

    def assert_hidden(self, selector: str) -> None:
        expect(self.locator(selector)).to_be_hidden()

    def assert_text(self, selector: str, expected: str | Pattern[str]) -> None:
        expect(self.locator(selector)).to_have_text(expected)

    def assert_contains_text(self, selector: str, expected: str | Pattern[str]) -> None:
        expect(self.locator(selector)).to_contain_text(expected)

    def assert_url(self, expected: str | Pattern[str]) -> None:
        expect(self.page).to_have_url(expected)

    def upload_file(self, selector: str, file_path: str | Path) -> None:
        logger.info("Upload file: %s", file_path)
        self.locator(selector).set_input_files(str(file_path))

    def download_by_click(self, selector: str, save_as: str | None = None) -> Path:
        logger.info("Download by click: %s", selector)
        # 下载必须先注册监听，再触发点击，否则可能错过浏览器下载事件。
        with self.page.expect_download() as download_info:
            self.click(selector)
        download: Download = download_info.value

        filename = save_as or download.suggested_filename
        target_path = DOWNLOAD_DIR / filename
        download.save_as(str(target_path))
        logger.info("Downloaded file saved: %s", target_path)
        return target_path

    def frame(self, selector: str) -> FrameLocator:
        return self.page.frame_locator(selector)

    def click_in_frame(self, frame_selector: str, selector: str) -> None:
        logger.info("Click in frame: %s -> %s", frame_selector, selector)
        self.frame(frame_selector).locator(selector).click()

    def fill_in_frame(self, frame_selector: str, selector: str, value: str) -> None:
        logger.info("Fill in frame: %s -> %s", frame_selector, selector)
        self.frame(frame_selector).locator(selector).fill(value)

    def accept_dialog_by_click(self, selector: str, prompt_text: str | None = None) -> Dialog:
        logger.info("Accept dialog triggered by: %s", selector)
        # 原生 alert/confirm/prompt 需要先监听，再执行触发动作。
        with self.page.expect_dialog() as dialog_info:
            self.click(selector)
        dialog = dialog_info.value
        dialog.accept(prompt_text)
        return dialog

    def dismiss_dialog_by_click(self, selector: str) -> Dialog:
        logger.info("Dismiss dialog triggered by: %s", selector)
        # 取消原生弹窗也要先监听，保证拿到对应 dialog 对象。
        with self.page.expect_dialog() as dialog_info:
            self.click(selector)
        dialog = dialog_info.value
        dialog.dismiss()
        return dialog

    def evaluate(self, script: str, arg: Any = None) -> Any:
        return self.page.evaluate(script, arg)
