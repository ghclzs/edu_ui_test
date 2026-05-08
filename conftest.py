from __future__ import annotations

import re
from collections.abc import Generator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from config.settings import AUTH_STATE_FILE, DOWNLOAD_DIR, ENV_CONFIG_FILE, SCREENSHOT_DIR
from utils.data_loader import load_yaml
from utils.logger import get_logger

logger = get_logger(__name__)


def pytest_addoption(parser: pytest.Parser) -> None:
    """注册运行时参数，方便在命令行切换环境、认证态和浏览器关闭延迟。"""
    parser.addoption("--env", action="store", default=None, help="Run environment: dev/test/staging")
    parser.addoption("--reuse-auth", action="store_true", default=False, help="Reuse saved login state")
    parser.addoption("--save-auth", action="store_true", default=False, help="Save login state after test")
    parser.addoption(
        "--close-delay",
        action="store",
        default=None,
        type=int,
        help="Seconds to keep browser open after each test (default: 10 for serial, 0 for parallel)",
    )


def pytest_configure(config: pytest.Config) -> None:
    """并行模式下默认关闭 close-delay，避免每个用例结束后白等。"""
    if config.getoption("--close-delay", default=None) is None:
        is_parallel = bool(getattr(config, "workerinput", None)) or config.getoption("-n", default=None) or config.getoption("--numprocesses", default=None)
        config.option.close_delay = 0 if is_parallel else 10


@pytest.fixture(scope="session")
def env_config(pytestconfig: pytest.Config) -> dict[str, Any]:
    """读取当前执行环境配置，默认使用 envs.yaml 中的 default 环境。"""
    all_config = load_yaml(ENV_CONFIG_FILE)
    env_name = pytestconfig.getoption("--env") or all_config.get("default", "test")
    envs = all_config.get("envs", {})

    if env_name not in envs:
        available = ", ".join(envs.keys())
        raise ValueError(f"Unknown env '{env_name}'. Available envs: {available}")

    config = dict(envs[env_name])
    config["env"] = env_name
    logger.info("Using environment: %s, base_url: %s", env_name, config.get("base_url"))
    return config


@pytest.fixture(scope="session")
def playwright_instance() -> Generator[Playwright, None, None]:
    """会话级 Playwright 实例，所有测试共用一次启动和销毁。"""
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def browser(pytestconfig: pytest.Config, playwright_instance: Playwright, env_config: dict[str, Any]) -> Generator[Browser, None, None]:
    """创建浏览器实例，并在有界面模式下使用默认窗口大小运行。"""
    browser_name = _get_browser_name(pytestconfig)
    headed = pytestconfig.getoption("--headed", default=False)
    slow_mo = pytestconfig.getoption("--slowmo", default=0)
    headless = False if headed else bool(env_config.get("headless", True))

    browser_type = getattr(playwright_instance, browser_name)
    launch_options: dict[str, Any] = {"headless": headless, "slow_mo": slow_mo}
    if browser_name == "chromium":
        system_browser_path = _get_system_chrome_path()
        if system_browser_path:
            # 优先使用系统浏览器，便于调试真实用户环境下的兼容问题。
            launch_options["executable_path"] = str(system_browser_path)

    browser = browser_type.launch(**launch_options)
    logger.info("Launched browser: %s, headless=%s", browser_name, headless)
    yield browser
    browser.close()


@pytest.fixture()
def context(
    pytestconfig: pytest.Config,
    browser: Browser,
    env_config: dict[str, Any],
) -> Generator[BrowserContext, None, None]:
    """为每个测试创建隔离上下文，支持复用或保存登录态。"""
    context_options: dict[str, Any] = {
        "base_url": env_config["base_url"],
        "accept_downloads": True,
        "viewport": None,
    }

    if pytestconfig.getoption("--reuse-auth") and AUTH_STATE_FILE.exists():
        context_options["storage_state"] = str(AUTH_STATE_FILE)
        logger.info("Reusing auth state: %s", AUTH_STATE_FILE)

    context = browser.new_context(**context_options)
    context.set_default_timeout(int(env_config.get("timeout", 10000)))
    yield context

    if pytestconfig.getoption("--save-auth"):
        context.storage_state(path=str(AUTH_STATE_FILE))
        logger.info("Saved auth state: %s", AUTH_STATE_FILE)

    context.close()


@pytest.fixture()
def page(pytestconfig: pytest.Config, context: BrowserContext) -> Generator[Page, None, None]:
    """为每个测试提供独立页面，并在结束后按配置保留一段观察时间。"""
    page = context.new_page()
    page.set_default_navigation_timeout(30000)
    yield page
    close_delay = pytestconfig.getoption("--close-delay") or 0
    if close_delay > 0:
        page.wait_for_timeout(close_delay * 1000)
    page.close()


@pytest.fixture(scope="session")
def base_url(env_config: dict[str, Any]) -> str:
    return str(env_config["base_url"])


@pytest.fixture()
def credentials(env_config: dict[str, Any]) -> dict[str, str]:
    return {
        "username": str(env_config["username"]),
        "password": str(env_config["password"]),
    }


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]):
    """测试失败时自动截图，并在 pytest-html 报告中附加截图。"""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)

    if report.when != "call" or not report.failed:
        return

    failure_reason = getattr(report, "longreprtext", "")
    if failure_reason:
        logger.error("Test failed reason:\n%s", failure_reason)
        _attach_allure_failure_reason(failure_reason)

    page = item.funcargs.get("page")
    if page is None:
        return
    screenshot_path = _build_screenshot_path(item.name)
    page.screenshot(path=str(screenshot_path), full_page=True)
    logger.error("Test failed, screenshot saved: %s", screenshot_path)
    _attach_allure_screenshot(screenshot_path)

    if hasattr(report, "extras"):
        from pytest_html import extras

        report.extras.append(extras.image(str(screenshot_path)))


def _build_screenshot_path(test_name: str) -> Path:
    """生成带用例名和时间戳的截图路径，避免不同失败截图互相覆盖。"""
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", test_name)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return SCREENSHOT_DIR / f"{safe_name}_{timestamp}.png"


def _attach_allure_failure_reason(failure_reason: str) -> None:
    """把失败 traceback 附加到 Allure 报告，便于报告中直接查看失败原因。"""
    try:
        import allure

        allure.attach(failure_reason, name="失败原因", attachment_type=allure.attachment_type.TEXT)
    except Exception as error:
        logger.warning("Failed to attach failure reason to Allure report: %s", error)


def _attach_allure_screenshot(screenshot_path: Path) -> None:
    """把失败截图附加到 Allure 报告。"""
    try:
        import allure

        allure.attach.file(str(screenshot_path), name="失败截图", attachment_type=allure.attachment_type.PNG)
    except Exception as error:
        logger.warning("Failed to attach screenshot to Allure report: %s", error)


def _get_browser_name(pytestconfig: pytest.Config) -> str:
    browser_option = pytestconfig.getoption("--browser", default="chromium")
    if isinstance(browser_option, (list, tuple)):
        return str(browser_option[0] if browser_option else "chromium")
    return str(browser_option)


def _get_system_chrome_path() -> Path | None:
    """按常见安装路径查找本机 Chrome/Edge。"""
    candidates = (
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    )
    return next((path for path in candidates if path.exists()), None)


