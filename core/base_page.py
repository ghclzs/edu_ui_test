"""公共页面基类模块。

封装 Playwright 常用操作（点击、输入、等待、断言、截图、下载等），
所有页面对象（LoginPage、MessagePage、PositionPage）均继承此类，
统一日志记录与异常处理风格，减少重复代码。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Pattern

from playwright.sync_api import Dialog, Download, FrameLocator, Locator, Page, expect

from config.settings import DOWNLOAD_DIR, SCREENSHOT_DIR
from utils.logger import get_logger

# 模块级 logger，所有 BasePage 子类共享同一日志实例。
logger = get_logger(__name__)


class BasePage:
    """公共页面基类，统一封装 Playwright 常用操作。

    子类通过继承此类获得 click、fill、assert_visible 等通用方法，
    无需在每个页面对象中重复编写 Playwright 原生调用。
    """

    def __init__(self, page: Page):
        """初始化页面对象，绑定 Playwright Page 实例。

        Args:
            page: Playwright 的 Page 对象，由 conftest.py 中的 page fixture 提供。
        """
        self.page = page

    # ---- 导航 ----

    def goto(self, url: str, wait_until: str = "load") -> None:
        """跳转到指定 URL，并等待页面加载完成。

        Args:
            url: 目标地址，可以是相对路径或完整 URL。
            wait_until: 等待条件，可选 'load'、'domcontentloaded'、'networkidle'。
        """
        logger.info("Goto: %s", url)
        self.page.goto(url, wait_until=wait_until)

    # ---- 元素定位 ----

    def locator(self, selector: str) -> Locator:
        """通过选择器获取 Locator 对象，用于链式调用或更细粒度操作。

        Args:
            selector: CSS/XPath 选择器。

        Returns:
            Playwright Locator 实例。
        """
        return self.page.locator(selector)

    # ---- 交互操作 ----

    def click(self, selector: str, timeout: float | None = None) -> None:
        """点击指定元素。

        Args:
            selector: CSS/XPath 选择器。
            timeout: 超时时间（毫秒），None 表示使用默认超时。
        """
        logger.info("Click: %s", selector)
        self.locator(selector).click(timeout=timeout)

    def double_click(self, selector: str) -> None:
        """双击指定元素。

        Args:
            selector: CSS/XPath 选择器。
        """
        logger.info("Double click: %s", selector)
        self.locator(selector).dblclick()

    def fill(self, selector: str, value: str, clear_first: bool = True) -> None:
        """向输入框填充文本，默认先清空旧值再输入。

        Args:
            selector: CSS/XPath 选择器。
            value: 要输入的文本内容。
            clear_first: 是否先清空输入框，默认 True（避免输入内容叠加）。
        """
        logger.info("Fill: %s", selector)
        target = self.locator(selector)
        if clear_first:
            # 部分输入框会保留旧值，默认先清空可避免输入内容叠加。
            target.clear()
        target.fill(value)

    def type_text(self, selector: str, value: str, delay: float = 50) -> None:
        """模拟键盘逐字输入（带延迟），适用于需要触发 keydown/keyup 事件的场景。

        Args:
            selector: CSS/XPath 选择器。
            value: 要输入的文本内容。
            delay: 每次按键间隔（毫秒），默认 50ms。
        """
        logger.info("Type text: %s", selector)
        self.locator(selector).type(value, delay=delay)

    def press(self, selector: str, key: str) -> None:
        """在指定元素上按下键盘按键（如 Enter、Tab、Escape）。

        Args:
            selector: CSS/XPath 选择器。
            key: 键盘按键名称，如 'Enter'、'ArrowDown'。
        """
        logger.info("Press %s on %s", key, selector)
        self.locator(selector).press(key)

    # ---- 读取操作 ----

    def get_text(self, selector: str) -> str:
        """获取元素的内部文本内容（去除首尾空白）。

        Args:
            selector: CSS/XPath 选择器。

        Returns:
            元素内部的文本字符串。
        """
        return self.locator(selector).inner_text().strip()

    def get_attribute(self, selector: str, name: str) -> str | None:
        """获取元素的指定 HTML 属性值。

        Args:
            selector: CSS/XPath 选择器。
            name: HTML 属性名，如 'href'、'value'。

        Returns:
            属性值字符串，属性不存在时返回 None。
        """
        return self.locator(selector).get_attribute(name)

    # ---- 等待操作 ----

    def wait_for_visible(self, selector: str, timeout: float | None = None) -> None:
        """等待指定元素变为可见状态。

        Args:
            selector: CSS/XPath 选择器。
            timeout: 超时时间（毫秒），None 使用默认超时。
        """
        self.locator(selector).wait_for(state="visible", timeout=timeout)

    def wait_for_hidden(self, selector: str, timeout: float | None = None) -> None:
        """等待指定元素变为隐藏状态。

        Args:
            selector: CSS/XPath 选择器。
            timeout: 超时时间（毫秒），None 使用默认超时。
        """
        self.locator(selector).wait_for(state="hidden", timeout=timeout)

    def wait_for_url(self, url: str | Pattern[str], timeout: float | None = None) -> None:
        """等待页面 URL 跳转到指定地址或匹配指定正则。

        Args:
            url: 期望的 URL 字符串或正则表达式。
            timeout: 超时时间（毫秒），None 使用默认超时。
        """
        self.page.wait_for_url(url, timeout=timeout)

    def wait_for_load_state(self, state: str = "networkidle") -> None:
        """等待页面达到指定加载状态。

        Args:
            state: 加载状态，可选 'load'、'domcontentloaded'、'networkidle'。
        """
        self.page.wait_for_load_state(state)

    # ---- 截图 ----

    def screenshot(self, name: str, full_page: bool = True) -> Path:
        """对当前页面截图并保存到 screenshots 目录。

        Args:
            name: 截图文件名（不含扩展名）。
            full_page: 是否截取整个页面（含滚动区域），默认 True。

        Returns:
            截图文件的绝对路径。
        """
        path = SCREENSHOT_DIR / f"{name}.png"
        self.page.screenshot(path=str(path), full_page=full_page)
        logger.info("Screenshot saved: %s", path)
        return path

    # ---- 断言操作 ----

    def assert_visible(self, selector: str) -> None:
        """断言指定元素可见。

        Args:
            selector: CSS/XPath 选择器。
        """
        expect(self.locator(selector)).to_be_visible()

    def assert_hidden(self, selector: str) -> None:
        """断言指定元素不可见。

        Args:
            selector: CSS/XPath 选择器。
        """
        expect(self.locator(selector)).to_be_hidden()

    def assert_text(self, selector: str, expected: str | Pattern[str]) -> None:
        """断言元素内部文本完全等于期望值。

        Args:
            selector: CSS/XPath 选择器。
            expected: 期望的文本字符串或正则表达式。
        """
        expect(self.locator(selector)).to_have_text(expected)

    def assert_contains_text(self, selector: str, expected: str | Pattern[str]) -> None:
        """断言元素内部文本包含期望值（部分匹配）。

        Args:
            selector: CSS/XPath 选择器。
            expected: 期望包含的文本字符串或正则表达式。
        """
        expect(self.locator(selector)).to_contain_text(expected)

    def assert_url(self, expected: str | Pattern[str]) -> None:
        """断言当前页面 URL 等于期望值。

        Args:
            expected: 期望的 URL 字符串或正则表达式。
        """
        expect(self.page).to_have_url(expected)

    # ---- 文件上传与下载 ----

    def upload_file(self, selector: str, file_path: str | Path) -> None:
        """向文件上传控件设置本地文件。

        Args:
            selector: 文件输入框的 CSS/XPath 选择器。
            file_path: 本地文件的路径。
        """
        logger.info("Upload file: %s", file_path)
        self.locator(selector).set_input_files(str(file_path))

    def download_by_click(self, selector: str, save_as: str | None = None) -> Path:
        """点击触发下载，并将下载文件保存到 downloads 目录。

        Args:
            selector: 触发下载的元素选择器。
            save_as: 保存的文件名，None 则使用浏览器建议的文件名。

        Returns:
            下载文件的绝对路径。
        """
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

    # ---- iframe 操作 ----

    def frame(self, selector: str) -> FrameLocator:
        """获取 iframe 的 FrameLocator，用于操作 iframe 内部元素。

        Args:
            selector: iframe 元素的 CSS/XPath 选择器。

        Returns:
            FrameLocator 实例。
        """
        return self.page.frame_locator(selector)

    def click_in_frame(self, frame_selector: str, selector: str) -> None:
        """在 iframe 内部点击指定元素。

        Args:
            frame_selector: iframe 元素的选择器。
            selector: iframe 内部目标元素的选择器。
        """
        logger.info("Click in frame: %s -> %s", frame_selector, selector)
        self.frame(frame_selector).locator(selector).click()

    def fill_in_frame(self, frame_selector: str, selector: str, value: str) -> None:
        """在 iframe 内部填充输入框。

        Args:
            frame_selector: iframe 元素的选择器。
            selector: iframe 内部输入框的选择器。
            value: 要输入的文本内容。
        """
        logger.info("Fill in frame: %s -> %s", frame_selector, selector)
        self.frame(frame_selector).locator(selector).fill(value)

    # ---- 原生对话框操作 ----

    def accept_dialog_by_click(self, selector: str, prompt_text: str | None = None) -> Dialog:
        """点击触发原生对话框（alert/confirm/prompt），并自动点击确认。

        Args:
            selector: 触发对话框的元素选择器。
            prompt_text: prompt 对话框中要输入的文本，仅 prompt 类型需要。

        Returns:
            Dialog 对象，可用于进一步断言对话框消息。
        """
        logger.info("Accept dialog triggered by: %s", selector)
        # 原生 alert/confirm/prompt 需要先监听，再执行触发动作。
        with self.page.expect_dialog() as dialog_info:
            self.click(selector)
        dialog = dialog_info.value
        dialog.accept(prompt_text)
        return dialog

    def dismiss_dialog_by_click(self, selector: str) -> Dialog:
        """点击触发原生对话框，并自动点击取消。

        Args:
            selector: 触发对话框的元素选择器。

        Returns:
            Dialog 对象，可用于进一步断言对话框消息。
        """
        logger.info("Dismiss dialog triggered by: %s", selector)
        # 取消原生弹窗也要先监听，保证拿到对应 dialog 对象。
        with self.page.expect_dialog() as dialog_info:
            self.click(selector)
        dialog = dialog_info.value
        dialog.dismiss()
        return dialog

    # ---- JavaScript 执行 ----

    def evaluate(self, script: str, arg: Any = None) -> Any:
        """在页面上下文中执行 JavaScript 脚本。

        Args:
            script: JavaScript 代码字符串。
            arg: 传递给脚本的参数。

        Returns:
            脚本执行的返回值。
        """
        return self.page.evaluate(script, arg)
