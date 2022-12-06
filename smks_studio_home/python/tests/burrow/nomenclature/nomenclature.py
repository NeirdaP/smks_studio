from typing import List


def or_join(words: List[str]) -> str:
    return "(" + "|".join(words) + ")"


PROJECT_NAME = "PROJ"
FILM_NAME = f"{PROJECT_NAME}001"
SEQUENCE_NAME = "SEQ0001"
SHOT_NAME = "SH0010"

LOWER_CAMEL_CASE = "([a-z]+|[a-z]+[A-Z0-9][A-Za-z0-9]+)"

PROJECT = "[A-Z]{2,4}"
EPISODE = "[A-Z]{2-3}[0-9]{3}"
ASSET = "[a-zA-Z]{0,20}"
SHOT = "SH[0-9]{4}"
SEQUENCE = "SEQ[0-9]{4}"
DESCRIPTION = "[a-zA-Z0-9]{1,20}"
TASK = "[A-Z]{2,3}"
VERSION = "[0-9]{2}"
VS_VERSION = "(VALID|WORK|HEAD|V[0-9]{4})"
EXTENSION = "[a-z]{,5}"

ASSET_TYPE = or_join(["CH", "CM", "ST", "FX", "MT", "PR", "LB"])
ASSET_TASK = or_join(
    ["MOD", "TEX", "RIG", "FAC", "ACT", "GRM", "FUR", "CTH", "SHD"]
)
SHOT_TASK = or_join(
    ["CAM", "LYT", "ANM", "CFL", "CFA", "LGT", "FXS", "CMP", "CRD", "PLH"]
)

ASSET_WORK = f"{PROJECT}_{ASSET_TYPE}_{ASSET}_{ASSET_TASK}({VERSION})?.{EXTENSION}"
ASSET_PRODUCT = f"{PROJECT}_{ASSET_TYPE}_{ASSET}-{DESCRIPTION}_{ASSET_TASK}"
ASSET_PRODUCT_EXT = f"{ASSET_PRODUCT}.{EXTENSION}"

SHOT_WORK = f"{PROJECT}_{SEQUENCE}_{SHOT}_{SHOT_TASK}({VERSION})?.{EXTENSION}"
SHOT_PRODUCT = f"{PROJECT}_{SEQUENCE}_{SHOT}-{DESCRIPTION}_{SHOT_TASK}"
SHOT_PRODUCT_EXT = f"{SHOT_PRODUCT}.{EXTENSION}"
