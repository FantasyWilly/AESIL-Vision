#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : framebuffer_factory.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 統一建立各類影像來源
    • 管理 FrameBuffer 與 Config 類別對應
    • 提供影像來源類型查詢

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 專案模組
from vision_core_pkg.framebuffer import (
    BaseFrameBuffer,
    V4L2FrameBuffer,
    RTSPFrameBuffer,
    UDPFrameBuffer,
    SHMFrameBuffer,
    PiMIPIFrameBuffer,
)

from vision_core_pkg.framebuffer_config import (
    BaseFrameBufferConfig,
    V4L2FrameBufferConfig,
    RTSPFrameBufferConfig,
    UDPFrameBufferConfig,
    SHMFrameBufferConfig,
    PiMIPIFrameBufferConfig,
)


# ------------------------------------------------------------------------------------ #
# FrameBuffer 影像來源工廠
# ------------------------------------------------------------------------------------ #
class FrameBufferFactory:

    # --- FrameBuffer 與設定類別統一對照 --- #
    _SOURCES: dict[
        str,
        tuple[type[BaseFrameBuffer], type[BaseFrameBufferConfig]],
    ] = {
        "v4l2": (V4L2FrameBuffer, V4L2FrameBufferConfig),
        "rtsp": (RTSPFrameBuffer, RTSPFrameBufferConfig),
        "udp": (UDPFrameBuffer, UDPFrameBufferConfig),
        "shm": (SHMFrameBuffer, SHMFrameBufferConfig),
        "pi_mipi": (PiMIPIFrameBuffer, PiMIPIFrameBufferConfig),
    }

    # ---------------------------- 取得支援的影像來源 ---------------------------- #
    @classmethod
    def supported_sources(cls) -> tuple[str, ...]:
        return tuple(cls._SOURCES)

    # ---------------------------- 查詢影像來源類別 ---------------------------- #
    @classmethod
    def _get_source(
        cls,
        source_type: str,
    ) -> tuple[type[BaseFrameBuffer], type[BaseFrameBufferConfig]]:

        # --- 統一影像來源名稱 --- #
        name = source_type.strip().lower()

        # --- 查詢影像來源對應類別 --- #
        try:
            return cls._SOURCES[name]

        except KeyError:
            supported = ", ".join(cls.supported_sources())

            raise ValueError(
                f"不支援的影像來源: {source_type}, 支援類型: {supported}"
            ) from None

    # ---------------------------- 取得影像來源設定類別 ---------------------------- #
    @classmethod
    def get_config(
        cls,
        source_type: str,
    ) -> type[BaseFrameBufferConfig]:

        _, config_class = cls._get_source(source_type)

        return config_class

    # ---------------------------- 建立 FrameBuffer 影像來源 ---------------------------- #
    @classmethod
    def create(
        cls,
        source_type: str,
        **kwargs,
    ) -> BaseFrameBuffer:

        source_class, _ = cls._get_source(source_type)

        return source_class(**kwargs)