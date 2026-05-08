from pathlib import Path
from typing import Any

import yaml


def load_yaml(file_path: str | Path) -> dict[str, Any]:
    """加载 YAML 配置或测试数据，并确保顶层结构是字典。"""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"YAML file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        # 空文件按空字典处理，方便后续调用方统一读取。
        content = yaml.safe_load(file) or {}

    if not isinstance(content, dict):
        # 当前项目的配置和数据都约定为 key-value 映射，不支持列表作为顶层。
        raise ValueError(f"YAML content must be a mapping: {path}")

    return content
