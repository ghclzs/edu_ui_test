from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import Element

import pytest

from config.settings import ALLURE_REPORT_DIR, ALLURE_RESULTS_DIR, ENV_CONFIG_FILE, JUNIT_XML_PATH
from utils.data_loader import load_yaml


PYTEST_ADDOPTS_FOR_ALLURE = "-ra --strict-markers --strict-config -n auto --dist=loadfile"


def main() -> int:
    """运行默认测试范围，并生成 Allure 测试报告。"""
    extra_args = sys.argv[1:]
    allure_plugin_available = _is_allure_pytest_available()
    pytest_args = _build_pytest_args(extra_args, allure_plugin_available)
    exit_code = pytest.main(pytest_args)
    stats = _load_test_stats(JUNIT_XML_PATH)
    served_report: ServedReportURLs | None = None
    if allure_plugin_available:
        served_report = _generate_allure_report(ALLURE_RESULTS_DIR, ALLURE_REPORT_DIR)
    _notify_wechat_work_allure_summary(exit_code, stats, ALLURE_REPORT_DIR, served_report)
    return exit_code


def _build_pytest_args(extra_args: list[str], allure_plugin_available: bool) -> list[str]:
    """构建 pytest 参数，默认运行所有用例并输出 Allure 原始结果。"""
    args: list[str] = []
    # 覆盖 pytest.ini 中的 pytest-html 配置，run.py 只生成 Allure 测试报告。
    args.extend(["-o", f"addopts={PYTEST_ADDOPTS_FOR_ALLURE}"])
    if allure_plugin_available and not _has_option(extra_args, "--alluredir"):
        args.extend([f"--alluredir={ALLURE_RESULTS_DIR}", "--clean-alluredir"])
    elif not allure_plugin_available:
        print("allure-pytest is not installed, skip Allure result generation.")
        print("Install it with: pip install allure-pytest")
    # 生成 junit 便于统计通过/失败/异常/跳过，用于企业微信群通知排版。
    if not _has_junit_xml_option(extra_args):
        args.append(f"--junitxml={JUNIT_XML_PATH}")
    args.extend(extra_args)
    return args


@dataclass(frozen=True)
class ServedReportURLs:
    """HTTP 预览 Allure 报告后的访问地址集合。"""

    bind_host: str
    port: int
    local_url: str
    lan_url: str | None


def _generate_allure_report(results_dir: Path, report_dir: Path) -> ServedReportURLs | None:
    """调用本机 Allure CLI 生成可打开的 HTML 报告，并拉起 HTTP 预览服务。"""
    if not any(results_dir.iterdir()):
        print("Allure result directory is empty, skip HTML report generation:", results_dir)
        return None

    allure_cli = shutil.which("allure")
    if allure_cli is None:
        print("Allure results generated:", results_dir)
        print("Allure CLI not found, skip HTML report generation.")
        print("Install Allure CLI, then run: allure generate reports/allure-results -o reports/allure-report --clean")
        return None

    try:
        subprocess.run(
            [allure_cli, "generate", str(results_dir), "-o", str(report_dir), "--clean"],
            check=False,
        )
    except FileNotFoundError:
        print("Allure CLI command not found, skip HTML report generation.")
        print("Manual command: allure generate reports/allure-results -o reports/allure-report --clean")
        return None
    return _print_allure_report_address(report_dir)


def _print_allure_report_address(report_dir: Path) -> ServedReportURLs:
    """启动 HTTP 服务并打印 Allure 报告地址（可含局域网访问地址）。"""
    served = _start_report_server(report_dir)
    print("Allure report generated:", report_dir)
    print("Allure report (本机)：", served.local_url)
    if served.lan_url:
        print("Allure report (局域网同事可访问)：", served.lan_url)
        print("若同事无法访问，请在 Windows 防火墙中放行端口", served.port, "（或通过历史报告静态托管访问）。")
    elif served.bind_host == "0.0.0.0":
        print("已监听 0.0.0.0 ，端口：", served.port, "但未自动检测到局域网 IPv4。")
        print("请在本机 ipconfig 查看 IPv4，将浏览器地址改为 http://<IPv4>:" + str(served.port) + "/index.html 分享给同事。")
    else:
        print("监听地址仅本机，他人无法直连；可在 envs.yaml 设置 allure_report_bind_host: \"0.0.0.0\" 或通过历史报告托管。")
    print("不要使用 file:/// 路径直接打开 index.html，请使用上面的 http(s) 地址。")
    webbrowser.open(served.local_url)
    return served


def _resolve_allure_report_bind_host() -> str:
    """Allure HTTP 预览绑定地址：`0.0.0.0` 允许局域网访问。环境变量 ALLURE_REPORT_BIND_HOST 优先。"""
    env_host = os.environ.get("ALLURE_REPORT_BIND_HOST", "").strip()
    if env_host:
        return env_host
    try:
        root_config: dict[str, Any] = load_yaml(ENV_CONFIG_FILE)
    except Exception:
        return "0.0.0.0"
    host = str(root_config.get("allure_report_bind_host", "") or "").strip()
    return host if host else "0.0.0.0"


def _resolve_allure_report_lan_host() -> str | None:
    """同事访问时在链接里展示的主机名或 IP（如 192.168.1.138）。环境变量 ALLURE_REPORT_LAN_HOST 优先。"""
    env_h = os.environ.get("ALLURE_REPORT_LAN_HOST", "").strip()
    if env_h:
        return env_h
    try:
        root_config: dict[str, Any] = load_yaml(ENV_CONFIG_FILE)
    except Exception:
        return None
    h = str(root_config.get("allure_report_lan_host", "") or "").strip()
    return h if h else None


def _resolve_allure_report_http_port() -> int | None:
    """固定预览端口；未配置返回 None，由系统自动选端口。"""
    env_p = os.environ.get("ALLURE_REPORT_HTTP_PORT", "").strip()
    if env_p.isdigit():
        p = int(env_p)
        return p if 1 <= p <= 65535 else None
    try:
        root_config: dict[str, Any] = load_yaml(ENV_CONFIG_FILE)
    except Exception:
        return None
    raw = root_config.get("allure_report_http_port")
    if raw is None:
        return None
    try:
        p = int(str(raw).strip())
    except ValueError:
        return None
    return p if 1 <= p <= 65535 else None


def _allocate_report_http_port(bind_host: str) -> int:
    """选用配置的固定端口；若被占用则回退随机端口。"""
    fixed = _resolve_allure_report_http_port()
    if fixed is None:
        return _pick_free_tcp_port(bind_host)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((bind_host, fixed))
            return fixed
        except OSError:
            print(f"[run.py] Allure 预览配置的端口 {fixed} 不可用，改用随机端口。请关闭占用进程或换一个 allure_report_http_port。")
            return _pick_free_tcp_port(bind_host)


def _guess_lan_ipv4() -> str | None:
    """推测本机在局域网中被访问时可用的 IPv4（非严谨多网卡场景下取其一）。"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        try:
            udp.connect(("8.8.8.8", 53))
            ip = udp.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
        except OSError:
            pass
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET, socket.SOCK_STREAM):
            addr = info[4][0]
            if addr and not addr.startswith("127."):
                return addr
    except OSError:
        pass
    return None


def _start_report_server(report_dir: Path) -> ServedReportURLs:
    """用 HTTP 提供服务，避免 Allure 在 file:// 下无法加载 JSON。"""
    bind_host = _resolve_allure_report_bind_host()
    port = _allocate_report_http_port(bind_host)
    subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", bind_host, "--directory", str(report_dir)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    local_url = f"http://127.0.0.1:{port}/index.html"
    lan_display = (_resolve_allure_report_lan_host() or "").strip()
    lan_url: str | None = None
    if bind_host == "0.0.0.0":
        host_for_lan = lan_display or (_guess_lan_ipv4() or "")
        if host_for_lan:
            lan_url = f"http://{host_for_lan}:{port}/index.html"
    elif bind_host not in ("127.0.0.1", "localhost", "::1"):
        lan_url = f"http://{bind_host}:{port}/index.html"
    return ServedReportURLs(bind_host=bind_host, port=port, local_url=local_url, lan_url=lan_url)


def _pick_free_tcp_port(bind_host: str) -> int:
    """在即将用于 http.server 的 bind 地址上选一个可用端口。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((bind_host, 0))
        return int(sock.getsockname()[1])


def _is_allure_pytest_available() -> bool:
    """判断当前 Python 环境是否安装了 allure-pytest 插件。"""
    return importlib.util.find_spec("allure_pytest") is not None


def _has_option(args: list[str], option_name: str) -> bool:
    """判断命令行中是否已显式传入某个 pytest 参数。"""
    return any(arg == option_name or arg.startswith(f"{option_name}=") for arg in args)


def _has_junit_xml_option(args: list[str]) -> bool:
    """判断是否已传入 junit-xml 路径，避免重复追加。"""
    for arg in args:
        if arg.startswith("--junitxml=") or arg.startswith("--junit-xml="):
            return True
        if arg in ("--junitxml", "--junit-xml"):
            return True
    return False


@dataclass(frozen=True)
class TestRunStats:
    """从 pytest junit 解析出的用例统计。"""

    total: int
    passed: int
    failed: int
    errors: int
    skipped: int

    @property
    def pass_rate_percent(self) -> float:
        if self.total <= 0:
            return 0.0
        return round(100.0 * self.passed / self.total, 1)

    @property
    def failed_or_error(self) -> int:
        return self.failed + self.errors


def _load_test_stats(junit_path: Path) -> TestRunStats:
    """解析 pytest 生成的 JUnit XML，汇总用例数。"""
    if not junit_path.exists():
        return TestRunStats(0, 0, 0, 0, 0)
    try:
        tree = ET.parse(junit_path)
        root = tree.getroot()
    except ET.ParseError:
        return TestRunStats(0, 0, 0, 0, 0)

    total = failures = errors = skipped = 0
    suites: list[Element] = []
    if root.tag == "testsuites":
        suites = list(root.findall("testsuite"))
    elif root.tag == "testsuite":
        suites = [root]

    for ts in suites:
        total += int(ts.get("tests", 0) or 0)
        failures += int(ts.get("failures", 0) or 0)
        errors += int(ts.get("errors", 0) or 0)
        skipped += int(ts.get("skipped", 0) or 0)

    passed = total - failures - errors - skipped
    if passed < 0:
        passed = 0
    return TestRunStats(total=total, passed=passed, failed=failures, errors=errors, skipped=skipped)


def _resolve_wechat_work_webhook_url() -> str:
    """优先读取环境变量 WECHAT_WORK_WEBHOOK_URL，其次读取 envs.yaml 根节点的 wechat_work_webhook_url。"""
    env_url = os.environ.get("WECHAT_WORK_WEBHOOK_URL", "").strip()
    if env_url:
        return env_url
    try:
        root_config: dict[str, Any] = load_yaml(ENV_CONFIG_FILE)
    except Exception:
        return ""
    return str(root_config.get("wechat_work_webhook_url", "") or "").strip()


def _resolve_wechat_work_history_url() -> str:
    """历史报告链接：环境变量优先，其次 envs.yaml 根节点 wechat_work_history_report_url。"""
    env_url = os.environ.get("WECHAT_WORK_HISTORY_REPORT_URL", "").strip()
    if env_url:
        return env_url
    try:
        root_config: dict[str, Any] = load_yaml(ENV_CONFIG_FILE)
    except Exception:
        return ""
    return str(root_config.get("wechat_work_history_report_url", "") or "").strip()


def _build_wechat_markdown_report(
    exit_code: int,
    stats: TestRunStats,
    report_dir: Path,
    served: ServedReportURLs | None,
) -> str:
    """按示例图排版企业微信 markdown（支持 color 与超链接）。"""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 有失败用例或 pytest 非 0 退出时展示失败头图
    header_bad = (stats.failed_or_error > 0) or (exit_code != 0)
    header_emoji = "❌" if header_bad else "✅"

    lines: list[str] = [
        f"{header_emoji} **Playwright UI 自动化测试报告**",
        "",
    ]

    if stats.failed_or_error > 0:
        lines.append(f'<font color="warning">存在 {stats.failed_or_error} 个失败/异常用例，请及时排查！</font>')
        lines.append("")
    elif exit_code != 0 and stats.total == 0:
        lines.append('<font color="warning">本次执行未生成用例统计（可能启动阶段失败）。</font>')
        lines.append("")

    if stats.total > 0:
        rate = stats.pass_rate_percent
        lines.append(f"**用例统计（共 {stats.total} 条，通过率 {rate}%）**")
        lines.append("")
        fail_color = "warning" if stats.failed > 0 else "comment"
        err_color = "warning" if stats.errors > 0 else "info"
        lines.append(f'✅ 通过 <font color="info">{stats.passed}</font>')
        lines.append(f'❌ 失败 <font color="{fail_color}">{stats.failed}</font>')
        lines.append(f'⚠️ 异常 <font color="{err_color}">{stats.errors}</font>')
        lines.append(f'⏭️ 跳过 <font color="comment">{stats.skipped}</font>')
        lines.append("")
    else:
        lines.append("**用例统计：** 未读到 `pytest-junit.xml` 或本次无执行用例。")
        lines.append("")

    lines.append(f"> **执行时间：** {ts}")
    lines.append(f'> **报告目录：** <font color="comment">{report_dir.resolve()}</font>')
    lines.append("")

    if served and (served.lan_url or served.local_url):
        if served.lan_url:
            lines.append(f"🔗 **本次报告（同事同局域网可打开）：** [打开 Allure 报告]({served.lan_url})")
            lines.append(f"🔗 **本机访问：** [本机浏览器打开]({served.local_url})")
            lines.append(
                f'> <font color="comment">请确保同事与您执行测试的电脑在同一局域网；若在 Windows 上同事仍无法访问，'
                f"放行入站端口 {served.port} 或将报告部署到可被公网或内网服务器访问的路径。</font>"
            )
        elif served.bind_host == "0.0.0.0":
            lines.append(f"🔗 **本次报告（本机）：** [点击打开 Allure 报告]({served.local_url})")
            lines.append(
                f'> <font color="comment">HTTP 已监听 0.0.0.0:{served.port}（同局域网访问需在通知链接中使用正确的局域网 IP）。</font>'
            )
        else:
            lines.append(f"🔗 **本次报告：** [点击打开 Allure 报告]({served.local_url})")
            lines.append(
                '> <font color="comment">当前监听为 127.0.0.1，他人无法打开；请在 envs.yaml 设置 '
                'allure_report_bind_host 为 `"0.0.0.0"` 或使用历史报告静态托管。</font>'
            )
    else:
        lines.append("🔗 **本次报告：** 暂无在线地址（请检查 Allure CLI 是否生成报告，或未启动预览服务）")

    history_url = _resolve_wechat_work_history_url()
    if history_url:
        lines.append(f"📚 **历史报告：** [查看所有历史执行记录]({history_url})")
    else:
        lines.append("📚 **历史报告：** 暂未配置")

    return "\n".join(lines)


def _notify_wechat_work_allure_summary(
    exit_code: int,
    stats: TestRunStats,
    report_dir: Path,
    served: ServedReportURLs | None,
) -> None:
    """测试与 Allure 流程结束后，向企业微信机器人推送与示例图一致的 markdown 卡片。"""
    webhook_url = _resolve_wechat_work_webhook_url()
    if not webhook_url:
        print("WeChat Work webhook URL not configured, skip notification.")
        return

    content = _build_wechat_markdown_report(exit_code, stats, report_dir, served)
    payload: dict[str, Any] = {"msgtype": "markdown", "markdown": {"content": content}}
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    request = urllib.request.Request(
        webhook_url,
        data=raw,
        headers={"Content-Type": "application/json; charset=UTF-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            response_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        print("WeChat Work webhook HTTP error:", exc.code, exc.reason)
        return
    except urllib.error.URLError as exc:
        print("WeChat Work webhook request failed:", exc.reason)
        return
    except OSError as exc:
        print("WeChat Work webhook I/O failed:", exc)
        return

    try:
        parsed: dict[str, Any] = json.loads(response_body)
    except json.JSONDecodeError:
        print("WeChat Work webhook unexpected response:", response_body)
        return

    errcode = parsed.get("errcode")
    if errcode == 0:
        print("WeChat Work notification sent.")
    else:
        print("WeChat Work webhook returned:", parsed)


if __name__ == "__main__":
    raise SystemExit(main())
