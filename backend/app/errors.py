"""User-facing error message translation."""

from __future__ import annotations

_ERROR_MAP: dict[str, str] = {
    "Video contains no readable frames": (
        "无法从视频中读取画面。请上传 MP4/MOV 格式的练习视频，"
        "确保 5–10 秒、全身入镜、光线充足。"
    ),
    "Unable to open video file": "无法打开视频文件，请换用 MP4 或 MOV 格式后重试。",
}


def translate_error(message: str) -> str:
    for key, zh in _ERROR_MAP.items():
        if key in message:
            return zh
    return message
