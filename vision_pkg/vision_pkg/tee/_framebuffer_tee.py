#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _framebuffer_tee.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 整合 FrameBuffer 影像來源與 GStreamer SHM 分流輸出器
    • 持續讀取最新 BGR 影格並發布至多個 SHM Socket
    • 監控 GStreamer SHM 分流管線狀態
    • 支援自訂執行條件與影像讀取逾時處理
    • 統一管理影像來源與 SHM 分流輸出資源

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
from collections.abc import Callable
from contextlib import ExitStack

# 專案模組
from vision_core_pkg.framebuffer import BaseFrameBuffer
from vision_core_pkg.tee import Tee


# ------------------------------------------------------------------------------------ #
# FrameBuffer SHM 分流輸出
# ------------------------------------------------------------------------------------ #
def run_tee(
    framebuffer: BaseFrameBuffer,
    width: int,
    height: int,
    paths: list[str],
    shm_size: int,
    *,
    keep_running: Callable[[], bool] = lambda: True,
) -> None:
    """
    持續讀取 FrameBuffer 最新影格並發布至多個 SHM Socket

    args:
        framebuffer  - FrameBuffer 影像來源物件
        width        - 影像寬度
        height       - 影像高度
        paths        - SHM 輸出 Socket 路徑列表
        shm_size     - SHM 共享記憶體容量 (Bytes)
        keep_running - 控制 SHM 分流是否持續執行的回呼函式
    """

    try:

        # --- 統一管理影像來源與 SHM 分流資源 --- #
        with ExitStack() as resources:

            # --- 註冊 FrameBuffer 資源釋放函式 --- #
            resources.callback(framebuffer.release)

            # --- 初始化 GStreamer SHM 分流輸出器 --- #
            output = Tee(
                width=width,
                height=height,
                output_paths=paths,
                shm_size=shm_size,
            )

            # --- 註冊 SHM 分流資源釋放函式 --- #
            resources.callback(output.close)

            # --- 持續讀取並分流最新影格 --- #
            while keep_running():

                # --- 檢查 GStreamer 管線狀態 --- #
                output.check_error()

                # --- 讀取最新影格與接收時間戳記 --- #
                sample = framebuffer.read_with_timestamp(timeout=0.5)

                # --- 檢查是否取得有效影格 --- #
                if sample is not None:

                    # 取得 BGR 影格, SHM 分流不傳遞原始時間戳記
                    frame, _received_ns = sample

                    # --- 將影格發布至所有 SHM Socket --- #
                    output.submit(frame)

    except KeyboardInterrupt:
        pass
