from __future__ import annotations

import allure
import pytest

from config.settings import DATA_DIR
from pages.login.login_page import LoginPage
from utils.data_loader import load_yaml


login_data = load_yaml(DATA_DIR / "login_data.yaml")
DEFAULT_PHONE_CODE = "123456"





@pytest.mark.login
@allure.epic("UI 自动化测试")
@allure.feature("登录")
@allure.parent_suite("登录")
@allure.suite("登录模块")
@allure.sub_suite("手机号登录")
class TestLogin:
    """登录相关测试用例。"""

    @pytest.mark.smoke
    @allure.title("手机号验证码登录成功")
    def test_phone_code_login_success(self, page):
        user = login_data["phone_code_user"]
        login_page = LoginPage(page)

        # 使用固定验证码完成手机号登录，并校验首页右上角账号信息。
        login_page.open_url(user["url"])
        login_page.login_by_phone_code(user["phone"], DEFAULT_PHONE_CODE)
        login_page.assert_phone_login_success()
        login_page.assert_logged_in_user(user["expected_name"], user["expected_company"])

