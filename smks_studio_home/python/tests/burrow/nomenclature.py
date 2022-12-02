from typing import List


def or_join(words: List[str]) -> str:
    return "(" + "|".join(words) + ")"


FILM_NAME = "PROJ001"
SEQUENCE_NAME = "SEQ0001"
SHOT_NAME = "SH0010"

LOWER_CAMEL_CASE = "([a-z]+|[a-z]+[A-Z0-9][A-Za-z0-9]+)"

PROJECT = "[A-Z]{2,4}"
EPISODE = "[A-Z]{2-3}[0-9]{3}"
TYPE = "[A-Z]{2}"
ASSET = "[a-zA-Z]{0,20}"
SHOT = "SH[0-9]{4}"
SEQUENCE = "SEQ[0-9]{4}"
DESCRIPTION = "[a-zA-Z0-9]{1,20}"
TASK = "[A-Z]{2,3}"
VERSION = "[0-9]{2}"
VS_VERSION = "(VALID|WORK|HEAD|V[0-9]{4})"
EXTENSION = "[a-z]{,5}"

TASK_ASSETS = or_join(
    ["MOD", "TEX", "SRF", "RIG", "FAC", "ACT", "GRM", "FUR", "CTH", "LKD"]
)
TASK_SHOTS = or_join(
    ["CAM", "LYT", "ANM", "CFL", "CFA", "LGT", "FXS", "CMP", "CRD", "PLH"]
)

ASSET_WORK = f"{PROJECT}_{TYPE}_{ASSET}_{TASK_ASSETS}({VERSION})?.{EXTENSION}"
ASSET_PRODUCT = f"{PROJECT}_{TYPE}_{ASSET}-{DESCRIPTION}_{TASK_ASSETS}"
ASSET_PRODUCT_EXT = f"{ASSET_PRODUCT}.{EXTENSION}"

SHOT_WORK = f"{PROJECT}_{SEQUENCE}_{SHOT}_{TASK_SHOTS}({VERSION})?.{EXTENSION}"
SHOT_PRODUCT = f"{PROJECT}_{SEQUENCE}_{SHOT}-{DESCRIPTION}_{TASK_SHOTS}"
SHOT_PRODUCT_EXT = f"{SHOT_PRODUCT}.{EXTENSION}"
