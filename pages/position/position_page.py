"""职位管理页面对象模块。

封装职位管理页的所有元素定位和操作方法，包括职位发布、列表搜索、
状态 tab 切换、职位详情查看，以及各种弹窗处理（薪资提示、未完成草稿等）。
"""

from __future__ import annotations

from datetime import date
from datetime import timedelta
import re
from typing import Any

from playwright.sync_api import Locator
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError
from playwright.sync_api import expect

from core.base_page import BasePage
from utils.logger import get_logger


# 模块级 logger，用于记录职位管理页的操作日志。
logger = get_logger(__name__)


class PositionPage(BasePage):
    """职位管理页面对象，封装职位发布、列表搜索、状态 tab 切换和相关弹窗处理。

    主要功能：
    - 发布职位（填写表单并提交）
    - 按条件搜索职位列表
    - 切换职位状态 tab（招聘中、审核中、审核失败、已下架、已关闭）
    - 查看职位详情弹窗
    - 处理未完成草稿弹窗和薪资提示弹窗
    """

    # ---- 页面路由 ----
    URL = "/position/post-position"  # 职位管理首页相对路径

    # ---- 登录状态标识 ----
    TOKEN_STORAGE_KEY = "yushun-token"  # localStorage 中存储业务 token 的 key

    # ---- 首页入口元素 ----
    PUBLISH_POSITION_ENTRY = "text=发布职位"  # 发布职位入口按钮

    # ---- 职位列表区域元素 ----
    POSITION_LIST_SEARCH = ".seek-module"  # 搜索筛选区域
    POSITION_LIST_ITEMS = ".word-position-item"  # 职位列表项
    POSITION_STATUS_TAB_NAV = ".word-cut-nav"  # 状态 tab 导航栏

    # ---- 职位详情弹窗元素 ----
    POSITION_DETAIL_DIALOG = ".position-detail-dialog"  # 职位详情弹窗

    # ---- 未完成职位草稿弹窗元素 ----
    UNFINISHED_POSITION_DIALOG = ".el-overlay:visible .el-dialog.custom-dialog-c"  # 草稿提示弹窗
    UNFINISHED_POSITION_DIALOG_BUTTON = ".el-dialog__footer .dialog-footer button"  # 弹窗底部按钮
    RESTART_EDIT_BUTTON_TEXT = "重新编辑"  # 重新编辑按钮文本

    def __init__(self, page: Page):
        """初始化职位管理页面对象。"""
        super().__init__(page)

    def open_url(self, url: str) -> None:
        """打开指定职位管理相关页面，并等待网络请求稳定。"""
        self.goto(url, wait_until="networkidle")

    def search_position_list(
        self,
        *,
        keyword: str,
        work_nature: str,
        work_category: str,
        position_type: str,
    ) -> None:
        """按职位名称、工作性质、工作类别和职位类型筛选职位列表。"""
        logger.info(
            "Search position list: keyword=%s, work_nature=%s, work_category=%s, position_type=%s",
            keyword,
            work_nature,
            work_category,
            position_type,
        )
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )
        self._wait_for_position_list()

        search = self.page.locator(self.POSITION_LIST_SEARCH)
        search.locator("input[placeholder='搜索']").fill(keyword)
        # 三个筛选项都是 Element Plus 下拉框，需要展开后从浮层选项中点击。
        self._select_search_filter("全部工作性质", work_nature)
        self._select_search_filter("全部工作类别", work_category)
        self._select_search_filter("全部职位类型", position_type)

        # 查询会触发列表接口刷新，等响应完成后再继续后续断言或操作。
        with self.page.expect_response(lambda response: "/api/" in response.url, timeout=30000):
            search.locator("button").filter(has_text="查询").click()

        self._wait_for_position_list(require_items=False)

    def reset_position_search(self) -> None:
        """重置职位列表搜索条件。"""
        logger.info("Reset position list search filters")
        search = self.page.locator(self.POSITION_LIST_SEARCH)
        # 重置同样会刷新列表接口，等待响应可减少后续用例受加载状态影响。
        with self.page.expect_response(lambda response: "/api/" in response.url, timeout=30000):
            search.locator("button").filter(has_text="重置").click()
        self._wait_for_position_list(require_items=False)

    def assert_first_position_title(self, expected_title: str) -> None:
        """断言职位列表第一条职位名称等于期望标题。"""
        # 搜索结果第一条职位名称需要和输入框里的搜索关键字一致。
        first_title = self.page.locator(self.POSITION_LIST_ITEMS).first.locator(".details h1")
        expect(first_title).to_have_text(expected_title, timeout=30000)

    def assert_first_position_detail_title_matches_list(self) -> None:
        """打开第一条职位详情，并断言详情弹窗标题与列表标题一致。"""
        self._wait_for_position_list()

        first_title = self.page.locator(self.POSITION_LIST_ITEMS).first.locator(".details h1")
        list_title = first_title.inner_text().strip()
        logger.info("Open first position detail: title=%s", list_title)
        first_title.click()

        detail_dialog = self.page.locator(self.POSITION_DETAIL_DIALOG)
        expect(detail_dialog).to_be_visible(timeout=10000)
        detail_title = detail_dialog.locator(".el-form-item").filter(has_text="职位标题：").locator(".value-t")
        expect(detail_title).to_have_text(list_title, timeout=10000)

    def switch_position_status_tabs(self, tab_names: list[str]) -> None:
        """按传入顺序切换职位状态 tab，并校验有数据时的首条状态。"""
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )
        self._wait_for_position_list()

        for tab_name in tab_names:
            logger.info("Switch position status tab: %s", tab_name)
            self._click_position_status_tab(tab_name)
            self._assert_first_position_status_if_present(tab_name)

    def go_to_publish_position(self) -> None:
        """从职位管理首页进入发布职位页面。"""
        logger.info("Click publish position entry")
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )
        self.page.locator(self.PUBLISH_POSITION_ENTRY).wait_for(state="visible", timeout=30000)
        self.page.locator(self.PUBLISH_POSITION_ENTRY).click()
        self._restart_unfinished_position_if_visible()
        self._wait_for_publish_form()

    def publish_position_by_ui(self, position_data: dict[str, Any]) -> dict[str, Any]:
        """通过 UI 填写并提交职位发布表单，返回提交接口结果。"""
        self.page.wait_for_function(
            "key => Boolean(window.localStorage.getItem(key))",
            arg=self.TOKEN_STORAGE_KEY,
        )
        self._wait_for_publish_form()

        title = self._build_position_title(position_data["title_prefix"])
        logger.info("Publish position by UI: title=%s", title)
        self._form_item(1).locator("input").fill(title)
        self._form_item(3).locator("textarea").fill(position_data["description"])
        self._select_first_job_type()
        self._select_recruit_time(int(position_data["recruit_days"]))
        self._select_dropdown_option(self._form_item(6), option_index=0)
        self._select_dropdown_option(self._form_item(7), option_index=0)
        self._select_salary_range(
            str(position_data["settlement_min_label"]),
            str(position_data["settlement_max_label"]),
        )
        self._select_dropdown_option(self._form_item(10), option_index=0)
        self._select_dropdown_option(self._form_item(11), option_index=2)
        self._select_dropdown_option(self._form_item(12), option_index=2)
        self._select_dropdown_option(self._form_item(13), option_index=1)
        self._select_dropdown_option(self._form_item(14), option_index=1)

        with self.page.expect_response(
            lambda response: "/api/edu-pm/v1/position/submit" in response.url
            and response.request.method == "POST",
            timeout=30000,
        ) as response_info:
            self.page.locator(".post-position-wrap button.btn").nth(2).click()
            self._confirm_salary_warning_if_visible()

        response = response_info.value
        response_data = response.json()
        result = {
            "ok": response_data.get("code") == 200,
            "id": response_data.get("data"),
            "title": title,
            "response": response_data,
        }
        logger.info("Published position by UI: title=%s, id=%s, response=%s", title, result["id"], response_data)
        return result

    def _confirm_salary_warning_if_visible(self) -> None:
        """如果薪资提示弹窗出现，则点击确认继续提交。"""
        warning_dialog = self.page.locator(".el-message-box").last
        try:
            warning_dialog.wait_for(state="visible", timeout=5000)
        except TimeoutError:
            return
        warning_dialog.locator(".el-message-box__btns button").first.click()

    def _restart_unfinished_position_if_visible(self) -> None:
        """如果存在未完成职位草稿弹窗，则选择重新编辑。"""
        # 未完成职位提示是 el-dialog 弹窗，不是 el-message-box，需按真实弹窗结构定位。
        unfinished_dialog = self.page.locator(self.UNFINISHED_POSITION_DIALOG).last
        try:
            unfinished_dialog.wait_for(state="visible", timeout=5000)
        except TimeoutError:
            return
        logger.info("Restart unfinished position draft")
        # 限定在当前弹窗 footer 内查找，避免误点页面上其他同名按钮。
        restart_button = unfinished_dialog.locator(self.UNFINISHED_POSITION_DIALOG_BUTTON).filter(
            has_text=self.RESTART_EDIT_BUTTON_TEXT
        ).first
        try:
            restart_button.wait_for(state="visible", timeout=3000)
            restart_button.click()
            expect(unfinished_dialog).to_be_hidden(timeout=10000)
        except TimeoutError:
            unfinished_dialog.locator(self.UNFINISHED_POSITION_DIALOG_BUTTON).first.click()
            expect(unfinished_dialog).to_be_hidden(timeout=10000)

    def _wait_for_publish_form(self) -> None:
        """等待发布职位表单核心字段渲染完成。"""
        self.page.wait_for_function('document.querySelectorAll(".post-position-wrap .el-form-item").length > 10')
        expect(self._form_item(1).locator("input")).to_be_visible()
        expect(self._form_item(3).locator("textarea")).to_be_visible()

    def _form_item(self, index: int) -> Locator:
        """按页面表单项下标获取发布职位表单项。"""
        return self.page.locator(".post-position-wrap .el-form-item").nth(index)

    def _wait_for_position_list(self, *, require_items: bool = True) -> None:
        """等待职位列表搜索区域稳定，可按需要求至少存在一条数据。"""
        expect(self.page.locator(self.POSITION_LIST_SEARCH)).to_be_visible(timeout=30000)
        # 搜索条件可能返回 0 条结果，查询后只要求搜索区域稳定即可。
        if require_items:
            expect(self.page.locator(self.POSITION_LIST_ITEMS).first).to_be_visible(timeout=30000)

    def _select_search_filter(self, placeholder: str, option_text: str) -> None:
        """在职位列表搜索区域选择一个下拉筛选项。"""
        search = self.page.locator(self.POSITION_LIST_SEARCH)
        search.locator(f"input[placeholder='{placeholder}']").click()
        # Element Plus 下拉选项会挂到 body 下，不能只在搜索区域内查找。
        options = self.page.locator(".el-popper:visible .el-select-dropdown__item")
        expect(options.first).to_be_visible(timeout=10000)
        options.filter(has_text=option_text).first.click()
        self.page.wait_for_timeout(300)

    def _click_position_status_tab(self, tab_name: str) -> None:
        """点击指定职位状态 tab，并校验 tab 处于选中状态。"""
        tab_item = self.page.locator(self.POSITION_STATUS_TAB_NAV).locator("li").filter(has_text=tab_name)
        tab_link = tab_item.get_by_text(tab_name, exact=True)

        # 切换 tab 会刷新职位列表接口；若接口已缓存未触发响应，也继续校验选中态。
        try:
            with self.page.expect_response(lambda response: "/api/" in response.url, timeout=30000):
                tab_link.click()
        except TimeoutError:
            logger.warning("No list response detected after switching tab: %s", tab_name)

        expect(tab_item).to_have_class(re.compile(r"\bactive\b"), timeout=10000)
        self._wait_for_position_list(require_items=False)

    def _assert_first_position_status_if_present(self, expected_status: str) -> None:
        """当当前 tab 有职位数据时，断言第一条职位状态等于期望状态。"""
        first_item = self.page.locator(self.POSITION_LIST_ITEMS).first
        try:
            first_item.wait_for(state="visible", timeout=3000)
        except TimeoutError:
            logger.info("No position data found under status tab: %s", expected_status)
            return

        # 当前 tab 有数据时，第一条职位右侧状态应和 tab 名称一致。
        first_status = first_item.locator(".box-right .status").get_by_text(expected_status, exact=True)
        expect(first_status).to_be_visible(timeout=10000)

    def _build_position_title(self, title_prefix: str) -> str:
        """根据标题前缀拼接当前时间，生成本次发布职位标题。"""
        now = self.page.evaluate(
            "() => { const d = new Date(); const p = v => String(v).padStart(2, '0'); return `${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`; }"
        )
        return f"{title_prefix}{now}"[:12]

    def _select_first_job_type(self) -> None:
        """选择职位类型弹窗中的第一个职位类型。"""
        self._form_item(4).locator(".el-select").click()
        popup = self.page.locator(".word-select-job-type-popup")
        expect(popup).to_be_visible(timeout=10000)
        popup.locator(".job-header .el-select").click()
        option = self.page.locator(".el-popper.select-popper:visible .el-select-dropdown__item")
        expect(option.first).to_be_visible(timeout=10000)
        option.first.click()
        expect(popup).to_be_hidden(timeout=10000)
        self.page.wait_for_timeout(1000)

    def _select_recruit_time(self, recruit_days: int) -> None:
        """选择招聘起止时间，结束日期为今天加指定天数。"""
        start_date = date.today()
        end_date = start_date + timedelta(days=recruit_days)
        self._form_item(5).locator("input").first.click()
        picker = self.page.locator(".el-picker-panel:visible")
        expect(picker).to_be_visible(timeout=10000)
        self._click_date_cell(picker, ".el-date-range-picker__content.is-left", start_date.day)
        end_panel = (
            ".el-date-range-picker__content.is-right"
            if (start_date.year, start_date.month) != (end_date.year, end_date.month)
            else ".el-date-range-picker__content.is-left"
        )
        self._click_date_cell(picker, end_panel, end_date.day)
        self.page.wait_for_timeout(500)

    def _click_date_cell(self, picker: Locator, panel_selector: str, day: int) -> None:
        """在日期面板中点击指定日期数字。"""
        cells = picker.locator(f"{panel_selector} td:not(.disabled) .el-date-table-cell__text")
        cells.get_by_text(str(day), exact=True).first.click()

    def _select_dropdown_option(
        self,
        form_item: Locator,
        *,
        option_index: int | None = None,
        option_text: str | None = None,
    ) -> None:
        """在指定表单项中选择下拉选项，支持按文本或下标选择。"""
        form_item.locator(".el-select").first.click()
        options = self.page.locator(".el-popper:visible .el-select-dropdown__item")
        expect(options.first).to_be_visible(timeout=10000)
        if option_text is not None:
            options.filter(has_text=option_text).first.click()
        elif option_index is not None:
            options.nth(option_index).click()
        else:
            options.first.click()
        self.page.wait_for_timeout(300)

    def _select_salary_range(self, min_salary: str, max_salary: str) -> None:
        """选择最低薪资、最高薪资和薪资单位。"""
        salary_selects = self._form_item(8).locator(".el-select")
        salary_selects.nth(0).click()
        self.page.locator(".el-popper:visible .el-select-dropdown__item").filter(has_text=min_salary).first.click()
        self.page.wait_for_timeout(300)

        salary_selects.nth(1).click()
        self.page.locator(".el-popper:visible .el-select-dropdown__item").filter(has_text=max_salary).first.click()
        self.page.wait_for_timeout(300)

        salary_selects.nth(2).click()
        self.page.locator(".el-popper:visible .el-select-dropdown__item").first.click()
        self.page.wait_for_timeout(300)
