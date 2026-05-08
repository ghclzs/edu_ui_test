"""全局路径与目录常量配置。

集中定义项目中所有目录和关键文件路径，避免在业务代码中硬编码路径。
运行时产物目录在模块导入时自动创建，确保截图、日志、报告等写入不会因目录不存在而失败。
"""

from pathlib import Path

# 项目根目录，其他路径都基于它派生，避免受当前命令执行目录影响。
ROOT_DIR = Path(__file__).resolve().parents[1]

# ---- 常用目录 ----
CONFIG_DIR = ROOT_DIR / "config"        # 配置文件目录（envs.yaml、auth_state.json）
DATA_DIR = ROOT_DIR / "data"            # 测试数据目录（YAML 格式）
LOG_DIR = ROOT_DIR / "logs"             # 日志输出目录（按天轮转）
REPORT_DIR = ROOT_DIR / "reports"       # 报告输出根目录
ALLURE_RESULTS_DIR = REPORT_DIR / "allure-results"   # Allure 原始结果目录
ALLURE_REPORT_DIR = REPORT_DIR / "allure-report"     # Allure HTML 报告目录
JUNIT_XML_PATH = REPORT_DIR / "pytest-junit.xml"     # JUnit XML 报告（用于统计用例数）
SCREENSHOT_DIR = ROOT_DIR / "screenshots"  # 失败截图保存目录
DOWNLOAD_DIR = ROOT_DIR / "downloads"       # 文件下载保存目录

# ---- 关键文件 ----
ENV_CONFIG_FILE = CONFIG_DIR / "envs.yaml"          # 多环境配置文件
AUTH_STATE_FILE = CONFIG_DIR / "auth_state.json"    # 登录态持久化文件（含 cookie/localStorage）

# 运行时产物目录不存在时自动创建，避免截图、报告、下载保存失败。
for directory in (LOG_DIR, REPORT_DIR, ALLURE_RESULTS_DIR, ALLURE_REPORT_DIR, SCREENSHOT_DIR, DOWNLOAD_DIR):
    directory.mkdir(parents=True, exist_ok=True)
