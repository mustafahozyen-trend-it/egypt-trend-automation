from __future__ import annotations
from typing import Any
from src.modules.logger import get_logger

logger = get_logger("pipeline_validator")


class PipelineValidator:

    def validate_dict(self, data: Any, name: str) -> dict:
        if isinstance(data, dict):
            return data

        logger.warning(f"{name} expected dict but got {type(data)}")
        return {}

    def validate_list(self, data: Any, name: str) -> list:
        if isinstance(data, list):
            return data

        logger.warning(f"{name} expected list but got {type(data)}")
        return []

    def safe_string(self, value: Any) -> str:
        if value is None:
            return ""

        if isinstance(value, str):
            return value

        return str(value)

    def safe_number(self, value: Any, default: float = 0.0) -> float:
        if isinstance(value, (int, float)):
            return float(value)

        try:
            return float(value)
        except Exception:
            return default

    def validate_pipeline_artifact(self, artifact: dict, name: str):
        issues = []

        if not isinstance(artifact, dict):
            issues.append("not_dict")

        for k, v in artifact.items():
            if v is None:
                issues.append(f"{k}_is_none")

        result = {
            "name": name,
            "passed": len(issues) == 0,
            "issues": issues,
        }

        logger.info(f"{name} validation passed={result['passed']}")
        return result