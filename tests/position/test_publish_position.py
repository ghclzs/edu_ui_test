"""职位管理模块测试用例。

测试职位管理页的核心功能，包括：
- 手机号登录后发布职位
- 按筛选条件搜索职位列表
- 切换职位状态 tab（招聘中、审核中等）
- 列表首条职位标题与详情弹窗一致性校验
所有用例需先通过手机号登录获取登录态。
"""

from __future__ import annotations

import allure
import pytest

from config.settings import DATA_DIR
from pages.login.login_page import LoginPage
from pages.position.position_page import PositionPage
from utils.data_loader import load_yaml


# 加载登录测试数据
login_data = load_yaml(DATA_DIR / "login_data.yaml")
# 测试环境固定验证码
DEFAULT_PHONE_CODE = "123456"
# 职位状态 tab 名称列表，依次切换验证
POSITION_STATUS_TABS = ["招聘中", "审核中", "审核失败", "已下架", "已关闭"]


@pytest.mark.position
@allure.epic("UI 自动化测试")
@allure.feature("职位管理")
@allure.parent_suite("职位管理")
@allure.suite("职位管理模块")
@allure.sub_suite("发布与列表")
class TestPosition:
    """职位管理相关测试用例。

    验证职位管理页的核心功能，包括：
    - 发布职位（填写表单并提交）
    - 按条件搜索职位列表并重置
    - 切换职位状态 tab 并校验选中态
    - 列表标题与详情弹窗标题一致性
    """

    def _login_by_phone(self, page) -> None:
        """通过手机号登录，并等待业务登录态写入 localStorage。

        这是一个内部辅助方法，被所有职位管理测试用例复用，
        避免在每个用例中重复编写登录代码。
        """
        user = login_data["phone_code_user"]
        login_page = LoginPage(page)

        # 职位相关用例复用手机号登录，登录态通过 localStorage token 判断。
        login_page.open_url(user["url"])
        login_page.login_by_phone_code(user["phone"], DEFAULT_PHONE_CODE)
        login_page.assert_phone_login_success()

    @pytest.mark.smoke
    @allure.title("手机号登录后发布职位")
    def test_publish_position_by_phone_login(self, page):
        """手机号登录后发布职位，断言提交接口返回成功。

        步骤：
        1. 手机号登录
        2. 进入发布职位页面（若存在未完成草稿则重新编辑）
        3. 填写职位发布表单
        4. 提交并断言接口返回 code=200、职位 ID 非空、标题前缀正确
        """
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
        """按筛选条件查询职位列表，断言首条结果标题与搜索关键字一致，然后重置筛选。

        步骤：
        1. 手机号登录
        2. 按关键字、工作性质、工作类别、职位类型筛选
        3. 断言第一条职位标题包含搜索关键字
        4. 重置筛选条件
        """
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
        """依次切换职位状态 tab，校验每个 tab 选中态和首条职位状态。

        步骤：
        1. 手机号登录
        2. 依次点击招聘中、审核中、审核失败、已下架、已关闭 tab
        3. 断言每个 tab 处于 active 选中状态
        4. 有数据时断言首条职位状态与 tab 名称一致
        """
        # 登录后在职位管理首页依次切换状态 tab。
        self._login_by_phone(page)

        position_page = PositionPage(page)
        position_page.switch_position_status_tabs(POSITION_STATUS_TABS)

    @pytest.mark.smoke
    @allure.title("列表首条职位标题与详情弹窗一致")
    def test_first_position_detail_title_matches_list(self, page):
        """点击列表首条职位，断言详情弹窗中职位标题与列表标题一致。

        步骤：
        1. 手机号登录
        2. 打开职位管理首页
        3. 获取列表第一条职位标题
        4. 点击打开详情弹窗
        5. 断言详情弹窗中的职位标题与列表标题一致
        """
        # 登录后打开职位管理首页，校验列表第一条和详情弹窗标题一致。
        self._login_by_phone(page)

        position_page = PositionPage(page)
        position_page.assert_first_position_detail_title_matches_list()
