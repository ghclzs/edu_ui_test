from __future__ import annotations

import allure
import pytest

from config.settings import DATA_DIR
from pages.login.login_page import LoginPage
from pages.position.position_page import PositionPage
from utils.data_loader import load_yaml


login_data = load_yaml(DATA_DIR / "login_data.yaml")
DEFAULT_PHONE_CODE = "123456"
POSITION_STATUS_TABS = ["招聘中", "审核中", "审核失败", "已下架", "已关闭"]


@pytest.mark.position
@allure.epic("UI 自动化测试")
@allure.feature("职位管理")
@allure.parent_suite("职位管理")
@allure.suite("职位管理模块")
@allure.sub_suite("发布与列表")
class TestPosition:
    """职位管理相关测试用例。"""

    def _login_by_phone(self, page) -> None:
        """通过手机号登录，并等待业务登录态写入。"""
        user = login_data["phone_code_user"]
        login_page = LoginPage(page)

        # 职位相关用例复用手机号登录，登录态通过 localStorage token 判断。
        login_page.open_url(user["url"])
        login_page.login_by_phone_code(user["phone"], DEFAULT_PHONE_CODE)
        login_page.assert_phone_login_success()

    @pytest.mark.smoke
    @allure.title("手机号登录后发布职位")
    def test_publish_position_by_phone_login(self, page):
        position_data = login_data["publish_position"]

        self._login_by_phone(page)

        position_page = PositionPage(page)
        # 从首页进入发布职位，若存在未完成草稿则重新编辑后继续发布流程。
        position_page.go_to_publish_position()
        result = position_page.publish_position_by_ui(position_data)

        assert result["ok"] is True, result["response"]
        assert result["id"], result["response"]
        assert result["title"].startswith(position_data["title_prefix"])

    @pytest.mark.smoke
    @allure.title("按筛选条件查询职位并重置")
    def test_search_position_list_by_filters(self, page):
        search_data = login_data["position_search"]

        # 登录后停留在职位管理首页，再按图片中的条件筛选职位列表。
        self._login_by_phone(page)

        position_page = PositionPage(page)
        position_page.search_position_list(
            keyword=search_data["keyword"],
            work_nature=search_data["work_nature"],
            work_category=search_data["work_category"],
            position_type=search_data["position_type"],
        )
        position_page.assert_first_position_title(search_data["keyword"])
        # 查询完成后重置筛选条件，避免影响同一会话里的后续操作。
        position_page.reset_position_search()

    @pytest.mark.smoke
    @allure.title("依次切换招聘职位状态标签")
    def test_switch_position_status_tabs(self, page):
        # 登录后在职位管理首页依次切换状态 tab。
        self._login_by_phone(page)

        position_page = PositionPage(page)
        position_page.switch_position_status_tabs(POSITION_STATUS_TABS)

    @pytest.mark.smoke
    @allure.title("列表首条职位标题与详情弹窗一致")
    def test_first_position_detail_title_matches_list(self, page):
        # 登录后打开职位管理首页，校验列表第一条和详情弹窗标题一致。
        self._login_by_phone(page)

        position_page = PositionPage(page)
        position_page.assert_first_position_detail_title_matches_list()
