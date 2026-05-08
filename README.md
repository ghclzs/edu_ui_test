# Python + pytest + Playwright Web UI 自动化测试框架

本项目是一套基于 Python 3.11+、pytest、Playwright for Python 的 Web UI 自动化测试框架示例，采用 Page Object Model，适合中大型项目长期维护。

## 目录结构

```text
eduuitest/
├── .github/
│   └── workflows/
│       └── ui-tests.yml          # GitHub Actions 示例流水线
├── config/
│   ├── __init__.py
│   ├── envs.yaml                 # 多环境配置
│   └── settings.py               # 项目路径和全局常量
├── core/
│   ├── __init__.py
│   └── base_page.py              # 公共页面基类和通用操作封装
├── data/
│   └── login_data.yaml           # 登录测试数据
├── downloads/                    # 文件下载目录
├── logs/                         # 日志目录
├── pages/
│   ├── __init__.py
│   ├── common/                   # 公共业务页面对象
│   │   └── __init__.py
│   └── login/
│       ├── __init__.py
│       └── login_page.py         # 登录页 Page Object
├── reports/                      # HTML 报告目录
├── screenshots/                  # 截图目录，失败截图会自动保存到这里
├── tests/
│   ├── __init__.py
│   └── login/
│       ├── __init__.py
│       └── test_login.py         # 登录测试用例
├── utils/
│   ├── __init__.py
│   ├── data_loader.py            # YAML 测试数据读取工具
│   └── logger.py                 # 日志工具
├── .gitignore
├── conftest.py                   # pytest fixtures 和 hooks
├── pytest.ini                    # pytest 配置
└── requirements.txt              # Python 依赖
```

## 文件作用说明

`requirements.txt` 管理 pytest、Playwright、HTML 报告、YAML 数据读取等依赖。

`pytest.ini` 统一测试发现规则、marker、日志输出和 HTML 报告路径。

`conftest.py` 管理 `browser/context/page` fixture，支持 `--env`、`--browser`、`--headed`、`--reuse-auth`、`--save-auth` 等命令行参数，并通过 pytest hook 实现失败自动截图。

`config/envs.yaml` 放不同环境的 `base_url`、账号、超时时间和无头模式开关。环境差异集中在配置文件中，测试代码不用硬编码域名和账号。

`core/base_page.py` 是所有页面对象的父类，封装点击、输入、等待、断言、截图、上传下载、iframe、弹窗等常用能力。

`pages/` 按业务模块组织 Page Object。测试用例只调用页面对象的方法，不直接散落 selector 和复杂操作。

`data/` 存放测试数据。示例使用 YAML，便于非研发同学维护，也方便后续替换为 Excel、CSV、数据库或测试数据平台。

`tests/` 按业务模块组织测试用例。建议一个业务模块一个子目录，复杂系统可继续按功能拆分。

`logs/`、`reports/`、`screenshots/`、`downloads/` 存放运行产物，便于本地排查和 CI 归档。

`.github/workflows/ui-tests.yml` 是 GitHub Actions 示例，也可平移到 Jenkins。

## 安装和运行

```bash
cd C:\Users\Administrator\Desktop\eduuitest
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
playwright install
```

运行测试：

```bash
pytest --env=test --browser=chromium
```

有界面运行：

```bash
pytest --env=test --browser=chromium --headed --slowmo=200
```

保存登录态：

```bash
pytest tests/login/test_login.py::test_login_success --env=test --save-auth
```

复用登录态：

```bash
pytest --env=test --reuse-auth
```

HTML 报告默认生成在：

```text
reports/report.html
```

## Jenkins 示例

```groovy
pipeline {
    agent any

    tools {
        python 'Python-3.11'
    }

    stages {
        stage('Install') {
            steps {
                bat 'python -m pip install --upgrade pip'
                bat 'pip install -r requirements.txt'
                bat 'playwright install'
            }
        }

        stage('UI Tests') {
            steps {
                bat 'pytest --env=test --browser=chromium'
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: 'reports/**, screenshots/**, logs/**', allowEmptyArchive: true
            publishHTML(target: [
                reportDir: 'reports',
                reportFiles: 'report.html',
                reportName: 'UI Test Report'
            ])
        }
    }
}
```

## 为什么这样设计

采用 Page Object Model 是为了把页面定位器和页面行为集中到 `pages/`，测试用例只描述业务流程，后续页面改版时优先改 Page Object，而不是全局搜索用例。

`conftest.py` 统一管理浏览器生命周期，可以保证每条用例使用独立 `context/page`，减少测试之间互相污染。`browser` 使用 session 级别复用，能降低启动成本。

多环境配置放在 `config/envs.yaml`，运行时通过 `--env` 切换，避免在代码里写死 dev、test、staging 地址和账号。

失败截图、日志和 HTML 报告属于测试基础设施，统一由 pytest hook 和配置处理。这样每个用例不需要重复写 try/except，也能保证失败证据完整。

登录态复用使用 Playwright 原生 `storage_state`。这比手动操作 Cookie 更稳定，也能同时保存 localStorage/sessionStorage，适合后台系统和中大型测试套件提速。

## 最佳实践

1. 页面选择器优先使用稳定属性，例如 `data-testid`、`data-cy`，少用复杂 XPath 和易变 CSS 层级。
2. 测试用例只写业务意图，不直接写底层 Playwright 操作。
3. 每个 Page Object 只负责一个页面或一个稳定业务区域，避免一个类无限膨胀。
4. 登录、造数、清理数据等能力优先沉淀为 fixture 或 API 工具，减少 UI 链路前置步骤。
5. 用例之间保持独立，不依赖执行顺序。
6. CI 中固定浏览器类型和运行环境，报告、截图、日志作为 artifact 归档。
7. 对核心链路加 `smoke` 标记，对全量回归加 `regression` 标记，方便流水线分层运行。
8. 不把真实密码、生产地址和敏感 token 提交到仓库，CI 中建议使用环境变量或凭据管理。
