"""YAML 数据加载工具模块。

提供统一的 YAML 文件加载接口，用于读取环境配置（envs.yaml）和测试数据（login_data.yaml 等）。
自动处理空文件和类型校验，确保返回值始终为字典结构。
"""

from pathlib import Path
from typing import Any

import yaml


def load_yaml(file_path: str | Path) -> dict[str, Any]:
    """加载 YAML 配置或测试数据，并确保顶层结构是字典。

    Args:
        file_path: YAML 文件的路径（字符串或 Path 对象）。

    Returns:
        解析后的字典对象。空文件返回空字典。

    Raises:
        FileNotFoundError: 文件不存在时抛出。
        ValueError: YAML 顶层结构不是字典时抛出。
    """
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
