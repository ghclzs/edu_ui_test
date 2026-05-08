from __future__ import annotations

import allure
import pytest

from config.settings import DATA_DIR
from pages.login.login_page import LoginPage
from pages.message.message_page import MessagePage
from utils.data_loader import load_yaml


login_data = load_yaml(DATA_DIR / "login_data.yaml")
DEFAULT_PHONE_CODE = "123456"
CHAT_MESSAGE = "Hello，你好啊，看到你的简历，觉得蛮合适，期待和你聊一下"
EXPECTED_RESUME_NAME = "曹彬0193"


@pytest.mark.message
@allure.epic("UI 自动化测试")
@allure.feature("消息管理")
@allure.parent_suite("消息管理")
@allure.suite("消息管理模块")
@allure.sub_suite("消息列表与沟通")
class TestMessageManagement:
    """消息管理相关测试用例。"""

    def _login_by_phone(self, page) -> None:
        """通过手机号登录，并等待业务登录态写入。"""
        user = login_data["phone_code_user"]
        login_page = LoginPage(page)

        login_page.open_url(user["url"])
        login_page.login_by_phone_code(user["phone"], DEFAULT_PHONE_CODE)
        login_page.assert_phone_login_success()

    @pytest.mark.smoke
    @allure.title("消息管理页面展示沟通中标签")
    def test_message_management_has_communicating_tab(self, page):
        """进入消息管理后，断言右侧消息列表和“沟通中”tab 展示。"""
        self._login_by_phone(page)

        message_page = MessagePage(page)
        message_page.go_to_message_management()
        message_page.assert_message_list_visible()
        message_page.assert_communicating_tab_visible()

    @pytest.mark.smoke
    @allure.title("聊天框发送消息并校验最新一条")
    def test_send_chat_message(self, page):
        """进入消息管理后，在聊天框输入内容并发送。"""
        self._login_by_phone(page)

        message_page = MessagePage(page)
        message_page.go_to_message_management()
        message_page.send_chat_message(CHAT_MESSAGE)
        message_page.assert_latest_chat_message(CHAT_MESSAGE)

    @pytest.mark.smoke
    @allure.title("打开在线简历并校验姓名后关闭")
    def test_open_online_resume_shows_user_name(self, page):
        """进入消息管理后，点击在线简历并断言简历用户姓名。"""
        self._login_by_phone(page)

        message_page = MessagePage(page)
        message_page.go_to_message_management()
        message_page.open_online_resume()
        message_page.assert_online_resume_user_name(EXPECTED_RESUME_NAME)
        message_page.close_online_resume()
