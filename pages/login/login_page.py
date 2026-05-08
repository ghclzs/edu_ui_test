"""登录页面对象模块。

封装登录页的所有元素定位和操作方法，包括账密登录、手机号验证码登录、
登录状态断言等。支持多种登录方式切换和协议勾选。
"""

from __future__ import annotations

from playwright.sync_api import Page
from playwright.sync_api import TimeoutError
from playwright.sync_api import expect

from core.base_page import BasePage


class LoginPage(BasePage):
    """登录页面对象，封装登录相关的元素定位与操作。

    支持两种登录方式：
    - 账密登录（用户名 + 密码）
    - 手机号验证码登录
    登录成功后通过右上角用户头像或 localStorage token 判断登录态。
    """

    # ---- 页面路由 ----
    URL = "/login"  # 登录页相对路径

    # ---- 账密登录元素 ----
    USERNAME_INPUT = "[data-testid='username'], input[name='username']"  # 用户名输入框
    PASSWORD_INPUT = "[data-testid='password'], input[name='password']"  # 密码输入框
    LOGIN_BUTTON = "[data-testid='login-button'], button[type='submit']"  # 登录按钮
    ERROR_MESSAGE = "[data-testid='login-error'], .login-error, .el-message--error"  # 登录错误提示
    USER_AVATAR = "[data-testid='user-avatar'], .user-avatar"  # 右上角用户头像（登录成功标识）

    # ---- 手机号登录元素 ----
    PHONE_LOGIN_TAB = "text=手机号登录"  # 手机号登录 tab 标签
    PHONE_INPUT = "[data-testid='phone'], input[name='phone'], input[placeholder='请输入手机号']"  # 手机号输入框
    CODE_INPUT = "[data-testid='code'], input[name='code'], input[placeholder='请输入验证码']"  # 验证码输入框
    AGREEMENT_CHECKBOX = "input.el-checkbox__original:not([disabled])"  # 用户协议复选框（原生 input）
    AGREEMENT_CHECKBOX_ICON = ".el-checkbox:not(.is-disabled) .el-checkbox__inner"  # 用户协议复选框（可视化图标，用于点击）
    PHONE_LOGIN_BUTTON = "[data-testid='login-button'], button.login-submit, button:has-text('登录')"  # 手机号登录按钮

    # ---- 登录状态标识 ----
    TOKEN_STORAGE_KEY = "yushun-token"  # localStorage 中存储业务 token 的 key
    LOGIN_READY_TIMEOUT = 10000  # 登录页元素就绪超时时间（毫秒）
    TOP_USER_NAME = ".top-user .name"  # 右上角用户姓名
    TOP_USER_COMPANY = ".top-user .info"  # 右上角用户所属公司

    def __init__(self, page: Page):
        """初始化登录页面对象。

        Args:
            page: Playwright Page 实例，由 conftest.py 的 page fixture 提供。
        """
        super().__init__(page)

    def open(self) -> None:
        """打开登录页（使用相对路径），并调整页面布局适配当前窗口。"""
        self.goto(self.URL, wait_until="domcontentloaded")
        self.fit_login_page_to_window()

    def open_url(self, url: str) -> None:
        """打开完整 URL 的登录页，等待手机号登录表单就绪。

        Args:
            url: 登录页完整 URL（如 https://zp-dev.groupyushun.com:8553/login）。
        """
        self.goto(url, wait_until="domcontentloaded")
        self.fit_login_page_to_window()
        self.wait_for_phone_login_ready()

    def login(self, username: str, password: str) -> None:
        """账密登录：填写用户名和密码后点击登录按钮。

        Args:
            username: 用户名。
            password: 密码。
        """
        self.fill(self.USERNAME_INPUT, username)
        self.fill(self.PASSWORD_INPUT, password)
        self.click(self.LOGIN_BUTTON)

    def login_by_phone_code(self, phone: str, code: str) -> None:
        """手机号验证码登录：切换到手机号登录 tab，填写手机号和验证码，勾选协议后点击登录。

        Args:
            phone: 手机号码。
            code: 验证码（测试环境使用固定验证码）。
        """
        self.switch_to_phone_login_if_needed()
        self.fill(self.PHONE_INPUT, phone)
        self.fill(self.CODE_INPUT, code)
        self.agree_to_terms()
        self.click(self.PHONE_LOGIN_BUTTON)

    def wait_for_phone_login_ready(self, timeout: float | None = None) -> None:
        """等待手机号登录表单就绪（手机号输入框可见）。

        如果初次等待超时，会尝试切换到手机号登录 tab 后再次等待。

        Args:
            timeout: 超时时间（毫秒），默认使用 LOGIN_READY_TIMEOUT。
        """
        try:
            self.page.locator(self.PHONE_INPUT).wait_for(state="visible", timeout=self.LOGIN_READY_TIMEOUT)
        except TimeoutError:
            self.switch_to_phone_login_if_needed()
            self.page.locator(self.PHONE_INPUT).wait_for(state="visible", timeout=self.LOGIN_READY_TIMEOUT)

    def switch_to_phone_login_if_needed(self) -> None:
        """切换到手机号登录 tab（如果当前不在手机号登录界面）。

        先检查手机号输入框是否已可见，如果不可见则点击“手机号登录” tab 切换。
        """
        phone_input = self.page.locator(self.PHONE_INPUT)
        try:
            phone_input.wait_for(state="visible", timeout=2000)
            return
        except TimeoutError:
            pass

        phone_login_tab = self.page.locator(self.PHONE_LOGIN_TAB)
        try:
            phone_login_tab.wait_for(state="visible", timeout=3000)
            phone_login_tab.click()
        except TimeoutError:
            pass

    def agree_to_terms(self) -> None:
        """勾选用户协议复选框（如果未勾选）。

        Element Plus 复选框的可见图标和原生 input 分离，
        需要点击图标而非原生 input 才能触发界面交互。
        """
        checkbox = self.page.locator(self.AGREEMENT_CHECKBOX)
        if checkbox.count() > 0 and not checkbox.is_checked():
            self.page.locator(self.AGREEMENT_CHECKBOX_ICON).click()

    def fit_login_page_to_window(self) -> None:
        """通过注入 CSS 调整登录页布局，适配浏览器窗口大小。

        登录页在本地浏览器窗口中可能被背景图挤压，
        统一视口宽高和登录容器定位，方便稳定定位元素。
        """
        self.page.add_style_tag(
            content="""
                html,
                body,
                #app {
                    width: 100vw !important;
                    min-width: 100vw !important;
                    height: 100vh !important;
                    margin: 0 !important;
                    overflow: hidden !important;
                }

                .login-container {
                    left: 0 !important;
                    right: 0 !important;
                    width: 100vw !important;
                    min-width: 100vw !important;
                    max-width: none !important;
                    margin: 0 !important;
                    transform: none !important;
                }

                .login-background {
                    position: fixed !important;
                    top: 0 !important;
                    right: 0 !important;
                    width: 62vw !important;
                    min-width: 720px !important;
                    height: 100vh !important;
                    object-fit: cover !important;
                    object-position: left center !important;
                }

                .login-weaper {
                    z-index: 2 !important;
                }
            """
        )

    def assert_login_success(self) -> None:
        """断言账密登录成功：等待页面加载完成，右上角用户头像可见。"""
        self.wait_for_load_state()
        self.assert_visible(self.USER_AVATAR)

    def assert_phone_login_success(self) -> None:
        """断言手机号登录成功：通过 localStorage 中是否写入 token 判断。

        比 URL 跳转断言更稳定，因为部分场景下登录后 URL 不会立即变化。
        """
        # 手机号登录成功后业务 token 会写入 localStorage，比单纯等跳转更稳定。
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )

    def assert_logged_in_user(self, expected_name: str, expected_company: str) -> None:
        """断言已登录用户的姓名和所属公司。

        右上角用户信息是登录后首页的关键业务标识。

        Args:
            expected_name: 期望的用户姓名。
            expected_company: 期望的用户所属公司。
        """
        expect(self.page.locator(self.TOP_USER_NAME)).to_have_text(expected_name, timeout=10000)
        expect(self.page.locator(self.TOP_USER_COMPANY)).to_have_text(expected_company, timeout=10000)

    def assert_login_failed(self, expected_message: str | None = None) -> None:
        """断言登录失败：错误提示可见，可选择性校验错误消息内容。

        Args:
            expected_message: 期望的错误提示文本，None 则只校验错误提示可见。
        """
        self.assert_visible(self.ERROR_MESSAGE)
        if expected_message:
            self.assert_contains_text(self.ERROR_MESSAGE, expected_message)
