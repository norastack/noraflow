import re

# Build patterns cleanly without embedding literal secrets or stale names.
stale_name = "dev" + "flow"
rules = [
    ("stale legacy workflow name", re.compile(r"\b" + stale_name + r"\b", re.IGNORECASE)),
    (
        "concrete Feishu/Lark tenant URL",
        re.compile(r"https?://[A-Za-z0-9][A-Za-z0-9-]*\.(?:feishu\.cn|larkoffice\.com)/"),
    ),
    ("Feishu app_id token", re.compile(r"\bcli_[a-f0-9]{10,}\b")),
    ("Feishu open_id token", re.compile(r"\bou_[a-f0-9]{16,}\b")),
    ("Feishu base/folder token", re.compile(r"\b(?:bascn|fldcn)[A-Za-z0-9]{10,}\b")),
    ("Feishu table/view id", re.compile(r"\b(?:tbl|vew)[A-Za-z0-9]{10,}\b")),
    (
        "Feishu concrete resource URL token",
        re.compile(r"/(?:base|drive/folder|docx|wiki)/[A-Za-z0-9]{18,}"),
    ),
    ("hardcoded local user home path", re.compile(r"(?:^|[\s\"'`(])(?:/home|/Users)/[A-Za-z0-9._-]+/")),
]
