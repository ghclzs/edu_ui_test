"""消息管理页面对象模块。

封装消息管理页的所有元素定位和操作方法，包括左侧菜单跳转、
消息列表断言、聊天消息发送与验证、在线简历查看与关闭等。
"""

from __future__ import annotations

from playwright.sync_api import Page
from playwright.sync_api import TimeoutError
from playwright.sync_api import expect

from core.base_page import BasePage
from utils.logger import get_logger


# 模块级 logger，用于记录消息管理页的操作日志。
logger = get_logger(__name__)


class MessagePage(BasePage):
    """消息管理页面对象，封装左侧菜单跳转和消息列表断言。

    主要功能：
    - 点击左侧菜单进入消息管理
    - 断言消息列表和“沟通中”tab 展示
    - 发送聊天消息并验证最新消息内容
    - 打开/关闭在线简历弹窗
    """

    # ---- 登录状态标识 ----
    TOKEN_STORAGE_KEY = "yushun-token"  # localStorage 中存储业务 token 的 key

    # ---- 左侧菜单元素 ----
    MESSAGE_MANAGEMENT_MENU = "消息管理"  # 菜单文本
    MESSAGE_MANAGEMENT_MENU_LINK = "span[alt='/message-manage/communicate']"  # 菜单链接元素

    # ---- 消息列表区域元素 ----
    MESSAGE_CONTENT = "#avue-view .communicate-main"  # 消息主内容区
    MESSAGE_LIST = "#avue-view .communicate-nav li"  # 消息列表项
    MESSAGE_TAB_WRAP = "#avue-view .tab-wrap"  # 消息 tab 区域（沟通中、已沟通等）

    # ---- loading 遮罩 ----
    FULLSCREEN_LOADING = ".el-loading-mask.is-fullscreen"  # 全屏 loading 遮罩（需等待消失后才能操作）

    # ---- 聊天区域元素 ----
    CHAT_INPUT = ".input-wrap textarea[placeholder='和Ta聊一聊']"  # 聊天输入框
    SEND_BUTTON = ".input-wrap button:has-text('发送')"  # 发送按钮
    CHAT_MESSAGE_CONTENT = ".communicate-wrap .chat-content"  # 聊天内容区
    WRITTEN_MESSAGES = ".communicate-wrap .written-message"  # 已发送的消息项（用于断言最新消息）

    # ---- 在线简历弹窗元素 ----
    ONLINE_RESUME_BUTTON = ".person-wrap .button.zx"  # 在线简历按钮
    ONLINE_RESUME_OVERLAY = ".el-overlay:visible"  # 弹窗遮罩层
    ONLINE_RESUME_CONTENT = ".el-overlay:visible .el-dialog__body .infomation"  # 简历内容区
    ONLINE_RESUME_CLOSE_BUTTON = "a.close"  # 简历弹窗关闭按钮（自定义样式，非 el-dialog 默认）

    def __init__(self, page: Page):
        """初始化消息管理页面对象。"""
        super().__init__(page)

    def go_to_message_management(self) -> None:
        """点击左侧消息管理菜单，并等待右侧消息区域加载完成。"""
        logger.info("Click message management menu")
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )
        self._wait_for_fullscreen_loading_hidden()
        self._click_message_management_menu()
        self._wait_for_fullscreen_loading_hidden()
        self._wait_for_message_page()

    def assert_communicating_tab_visible(self) -> None:
        """断言消息管理右侧 tab 区域中存在“沟通中”。"""
        communicating_tab = self.page.locator(self.MESSAGE_TAB_WRAP).locator(".tab-item").filter(has_text="沟通中")
        expect(communicating_tab).to_be_visible(timeout=10000)

    def assert_message_list_visible(self) -> None:
        """断言消息管理右侧已展示消息列表。"""
        expect(self.page.locator(self.MESSAGE_CONTENT)).to_be_visible(timeout=10000)
        expect(self.page.locator(self.MESSAGE_LIST).first).to_be_visible(timeout=10000)

    def send_chat_message(self, message: str) -> None:
        """在聊天输入框输入消息并点击发送。"""
        logger.info("Send chat message: %s", message)
        expect(self.page.locator(self.CHAT_INPUT)).to_be_visible(timeout=10000)
        self.page.locator(self.CHAT_INPUT).fill(message)
        self.page.locator(self.SEND_BUTTON).click()

    def assert_latest_chat_message(self, message: str) -> None:
        """断言聊天内容区最新一条消息等于指定文本。"""
        self.page.wait_for_function(
            """([selector, expected]) => {
                const messages = Array.from(document.querySelectorAll(selector));
                const latest = messages.at(-1);

                if (!latest) {
                    return false;
                }

                const sendStatus = latest.querySelector('.send-status');
                const fullText = latest.textContent || '';
                const statusText = sendStatus?.textContent || '';
                return fullText.replace(statusText, '').trim() === expected;
            }""",
            arg=[self.WRITTEN_MESSAGES, message],
            timeout=30000,
        )

    def open_online_resume(self) -> None:
        """点击聊天右侧人物信息中的在线简历按钮。"""
        logger.info("Click online resume button")
        expect(self.page.locator(self.ONLINE_RESUME_BUTTON)).to_be_visible(timeout=10000)
        self.page.locator(self.ONLINE_RESUME_BUTTON).click()

    def assert_online_resume_user_name(self, expected_name: str) -> None:
        """断言在线简历弹窗中展示指定用户姓名。"""
        # 在线简历通过 teleport 渲染到可见弹层中，限定在简历内容区断言避免匹配到聊天头部姓名。
        resume_content = self.page.locator(self.ONLINE_RESUME_CONTENT).filter(has_text=expected_name).last
        expect(resume_content).to_be_visible(timeout=30000)
        expect(resume_content).to_contain_text(expected_name, timeout=30000)

    def close_online_resume(self) -> None:
        """关闭当前打开的在线简历弹窗。"""
        logger.info("Close online resume dialog")
        resume_content = self.page.locator(self.ONLINE_RESUME_CONTENT).last
        expect(resume_content).to_be_visible(timeout=10000)
        # 在线简历的关闭按钮在弹窗 body 内部，是自定义的 a.close，不是 el-dialog 默认关闭按钮。
        resume_content.locator(self.ONLINE_RESUME_CLOSE_BUTTON).click()
        expect(resume_content).to_be_hidden(timeout=10000)

    def _wait_for_message_page(self) -> None:
        """等待消息管理页的主内容区和消息列表渲染完成。"""
        expect(self.page.locator(self.MESSAGE_CONTENT)).to_be_visible(timeout=30000)
        # 消息列表由接口异步加载，先等首条列表项出现再做后续断言。
        expect(self.page.locator(self.MESSAGE_LIST).first).to_be_visible(timeout=30000)
        expect(self.page.locator(self.CHAT_INPUT)).to_be_visible(timeout=30000)

    def _wait_for_fullscreen_loading_hidden(self) -> None:
        """等待全屏 loading 遮罩消失，避免点击左侧菜单时被遮罩拦截。"""
        self.page.wait_for_function(
            """selector => Array.from(document.querySelectorAll(selector)).every(element => {
                const style = window.getComputedStyle(element);
                const rect = element.getBoundingClientRect();

                return style.display === 'none'
                    || style.visibility === 'hidden'
                    || style.pointerEvents === 'none'
                    || rect.width === 0
                    || rect.height === 0;
            })""",
            arg=self.FULLSCREEN_LOADING,
            timeout=30000,
        )

    def _click_message_management_menu(self) -> None:
        """点击消息管理菜单；如果 loading 恰好重新出现，则等待后重试。"""
        menu = self.page.locator(self.MESSAGE_MANAGEMENT_MENU_LINK).filter(has_text=self.MESSAGE_MANAGEMENT_MENU)
        try:
            menu.click(timeout=30000)
        except TimeoutError:
            self._wait_for_fullscreen_loading_hidden()
            menu.click(timeout=30000)
