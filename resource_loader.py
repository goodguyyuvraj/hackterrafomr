"""Loads per-resource question templates and default values from resources/ folder.

Each resource folder contains:
  questions.yaml  — questions to ask the user for this resource type
  defaults.yaml   — default attribute values if the user provides no answer

This module is used by agent2_enrichment to drive question generation
and default filling. It is additive — existing hardcoded dicts in
agent2/agent3 remain as fallbacks.
"""
import yaml
from pathlib import Path

_RESOURCES_DIR = Path(__file__).parent / "resources"

# Maps Terraform resource type → resources/ subfolder name
TF_TYPE_TO_FOLDER: dict[str, str] = {
    "aws_s3_bucket":                   "s3",
    "aws_instance":                    "ec2",
    "aws_db_instance":                 "rds",
    "aws_vpc":                         "vpc",
    "aws_lb":                          "alb",
    "aws_lambda_function":             "lambda",
    "aws_eks_cluster":                 "eks",
    "aws_security_group":              "security_group",
    "aws_cloudfront_distribution":     "cloudfront",
    "aws_iam_role":                    "iam_role",
}


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_questions(tf_type: str) -> list[dict]:
    """Return the list of question dicts for a tf_type, or [] if not defined."""
    folder = TF_TYPE_TO_FOLDER.get(tf_type)
    if not folder:
        return []
    data = _load_yaml(_RESOURCES_DIR / folder / "questions.yaml")
    return data.get("questions", [])


def get_defaults(tf_type: str) -> dict:
    """Return the default attribute values for a tf_type, or {} if not defined."""
    folder = TF_TYPE_TO_FOLDER.get(tf_type)
    if not folder:
        return {}
    data = _load_yaml(_RESOURCES_DIR / folder / "defaults.yaml")
    return data.get("defaults", {})


def apply_defaults(resources: list) -> None:
    """Fill UNKNOWN / missing attrs with defaults from the resource YAML files.

    Only fills attributes that are genuinely missing or set to 'UNKNOWN'.
    Never overwrites a value already provided by the user or agent2.
    """
    for r in resources:
        defaults = get_defaults(r.get("tf_type", ""))
        r.setdefault("attrs", {})
        for key, value in defaults.items():
            current = r["attrs"].get(key, "UNKNOWN")
            if str(current).upper() in ("UNKNOWN", ""):
                r["attrs"][key] = value
