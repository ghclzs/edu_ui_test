from pathlib import Path


# 项目根目录，其他路径都基于它派生，避免受当前命令执行目录影响。
ROOT_DIR = Path(__file__).resolve().parents[1]

# 常用目录集中定义，测试代码只引用这些常量即可。
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"
LOG_DIR = ROOT_DIR / "logs"
REPORT_DIR = ROOT_DIR / "reports"
ALLURE_RESULTS_DIR = REPORT_DIR / "allure-results"
ALLURE_REPORT_DIR = REPORT_DIR / "allure-report"
JUNIT_XML_PATH = REPORT_DIR / "pytest-junit.xml"
SCREENSHOT_DIR = ROOT_DIR / "screenshots"
DOWNLOAD_DIR = ROOT_DIR / "downloads"

ENV_CONFIG_FILE = CONFIG_DIR / "envs.yaml"
AUTH_STATE_FILE = CONFIG_DIR / "auth_state.json"

# 运行时产物目录不存在时自动创建，避免截图、报告、下载保存失败。
for directory in (LOG_DIR, REPORT_DIR, ALLURE_RESULTS_DIR, ALLURE_REPORT_DIR, SCREENSHOT_DIR, DOWNLOAD_DIR):
    directory.mkdir(parents=True, exist_ok=True)
