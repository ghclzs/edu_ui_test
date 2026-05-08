"""日志工具模块。

提供项目统一的 logger 工厂函数，同时输出到控制台和按天轮转的日志文件。
所有模块通过 get_logger(__name__) 获取 logger 实例，避免重复添加 handler。
"""

import logging
from logging.handlers import TimedRotatingFileHandler

from config.settings import LOG_DIR


def get_logger(name: str = "ui-test") -> logging.Logger:
    """创建项目统一 logger，同时输出到控制台和按天轮转的日志文件。

    特点：
    - 控制台日志方便本地运行时实时观察
    - 文件日志按天轮转，保留 14 天，方便失败后回溯
    - 通过 handler 去重避免 pytest 多次导入时日志重复打印

    Args:
        name: logger 名称，建议使用模块名 ``__name__``。

    Returns:
        配置好的 Logger 实例。
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        # 避免 pytest 多次导入模块时重复添加 handler，导致日志重复打印。
        return logger

    logger.setLevel(logging.INFO)

    # 统一日志格式：时间 [级别] 模块名 - 消息
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 文件日志：每天凌晨轮转，保留 14 天历史日志
    file_handler = TimedRotatingFileHandler(
        LOG_DIR / "ui-test.log",
        when="midnight",
        backupCount=14,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    # 控制台日志方便本地运行时实时观察，文件日志方便失败后回溯。
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    # 禁止日志向上传播，避免根 logger 重复输出
    logger.propagate = False
    return logger
