from __future__ import annotations

from playwright.sync_api import Page
from playwright.sync_api import TimeoutError
from playwright.sync_api import expect

from core.base_page import BasePage


class LoginPage(BasePage):
    URL = "/login"

    USERNAME_INPUT = "[data-testid='username'], input[name='username']"
    PASSWORD_INPUT = "[data-testid='password'], input[name='password']"
    LOGIN_BUTTON = "[data-testid='login-button'], button[type='submit']"
    ERROR_MESSAGE = "[data-testid='login-error'], .login-error, .el-message--error"
    USER_AVATAR = "[data-testid='user-avatar'], .user-avatar"
    PHONE_LOGIN_TAB = "text=手机号登录"
    PHONE_INPUT = "[data-testid='phone'], input[name='phone'], input[placeholder='请输入手机号']"
    CODE_INPUT = "[data-testid='code'], input[name='code'], input[placeholder='请输入验证码']"
    AGREEMENT_CHECKBOX = "input.el-checkbox__original:not([disabled])"
    AGREEMENT_CHECKBOX_ICON = ".el-checkbox:not(.is-disabled) .el-checkbox__inner"
    PHONE_LOGIN_BUTTON = "[data-testid='login-button'], button.login-submit, button:has-text('登录')"
    TOKEN_STORAGE_KEY = "yushun-token"
    LOGIN_READY_TIMEOUT = 10000
    TOP_USER_NAME = ".top-user .name"
    TOP_USER_COMPANY = ".top-user .info"

    def __init__(self, page: Page):
        super().__init__(page)

    def open(self) -> None:
        self.goto(self.URL, wait_until="domcontentloaded")
        self.fit_login_page_to_window()

    def open_url(self, url: str) -> None:
        self.goto(url, wait_until="domcontentloaded")
        self.fit_login_page_to_window()
        self.wait_for_phone_login_ready()

    def login(self, username: str, password: str) -> None:
        self.fill(self.USERNAME_INPUT, username)
        self.fill(self.PASSWORD_INPUT, password)
        self.click(self.LOGIN_BUTTON)

    def login_by_phone_code(self, phone: str, code: str) -> None:
        self.switch_to_phone_login_if_needed()
        self.fill(self.PHONE_INPUT, phone)
        self.fill(self.CODE_INPUT, code)
        self.agree_to_terms()
        self.click(self.PHONE_LOGIN_BUTTON)

    def wait_for_phone_login_ready(self) -> None:
        try:
            self.page.locator(self.PHONE_INPUT).wait_for(state="visible", timeout=self.LOGIN_READY_TIMEOUT)
        except TimeoutError:
            self.switch_to_phone_login_if_needed()
            self.page.locator(self.PHONE_INPUT).wait_for(state="visible", timeout=self.LOGIN_READY_TIMEOUT)

    def switch_to_phone_login_if_needed(self) -> None:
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
        checkbox = self.page.locator(self.AGREEMENT_CHECKBOX)
        if checkbox.count() > 0 and not checkbox.is_checked():
            self.page.locator(self.AGREEMENT_CHECKBOX_ICON).click()

    def fit_login_page_to_window(self) -> None:
        # 登录页在本地浏览器窗口中可能被背景图挤压，统一视口方便稳定定位。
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
        self.wait_for_load_state()
        self.assert_visible(self.USER_AVATAR)

    def assert_phone_login_success(self) -> None:
        # 手机号登录成功后业务 token 会写入 localStorage，比单纯等跳转更稳定。
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )

    def assert_logged_in_user(self, expected_name: str, expected_company: str) -> None:
        # 右上角用户信息是登录后首页的关键业务标识。
        expect(self.page.locator(self.TOP_USER_NAME)).to_have_text(expected_name, timeout=10000)
        expect(self.page.locator(self.TOP_USER_COMPANY)).to_have_text(expected_company, timeout=10000)

    def assert_login_failed(self, expected_message: str | None = None) -> None:
        self.assert_visible(self.ERROR_MESSAGE)
        if expected_message:
            self.assert_contains_text(self.ERROR_MESSAGE, expected_message)
