import logging
from logging.handlers import TimedRotatingFileHandler

from config.settings import LOG_DIR


def get_logger(name: str = "ui-test") -> logging.Logger:
    """创建项目统一 logger，同时输出到控制台和按天轮转的日志文件。"""
    logger = logging.getLogger(name)
    if logger.handlers:
        # 避免 pytest 多次导入模块时重复添加 handler，导致日志重复打印。
        return logger

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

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
    logger.propagate = False
    return logger
