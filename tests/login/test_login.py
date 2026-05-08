"""登录模块测试用例。

测试手机号验证码登录功能，包括登录成功后的用户信息校验。
数据来源于 data/login_data.yaml 中的 phone_code_user 配置。
"""

from __future__ import annotations

import allure
import pytest

from config.settings import DATA_DIR
from pages.login.login_page import LoginPage
from utils.data_loader import load_yaml


# 加载登录测试数据
login_data = load_yaml(DATA_DIR / "login_data.yaml")
# 测试环境固定验证码，实际生产环境应通过接口获取
DEFAULT_PHONE_CODE = "123456"


@pytest.mark.login
@allure.epic("UI 自动化测试")
@allure.feature("登录")
@allure.parent_suite("登录")
@allure.suite("登录模块")
@allure.sub_suite("手机号登录")
class TestLogin:
    """登录相关测试用例。

    验证手机号验证码登录功能，包括：
    - 登录成功后 localStorage token 写入
    - 登录成功后右上角用户姓名和公司显示正确
    """

    @pytest.mark.smoke
    @allure.title("手机号验证码登录成功")
    def test_phone_code_login_success(self, page):
        """测试手机号验证码登录成功流程。

        步骤：
        1. 打开登录页
        2. 使用手机号和固定验证码登录
        3. 断言 localStorage 中 token 已写入
        4. 断言右上角用户姓名和公司与预期一致
        """
        user = login_data["phone_code_user"]
        login_page = LoginPage(page)

        # 使用固定验证码完成手机号登录，并校验首页右上角账号信息。
        login_page.open_url(user["url"])
        login_page.login_by_phone_code(user["phone"], DEFAULT_PHONE_CODE)
        login_page.assert_phone_login_success()
        login_page.assert_logged_in_user(user["expected_name"], user["expected_company"])

