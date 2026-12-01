#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _framebuffer_streaming.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 整合 FrameBuffer 影像來源與 GStreamer 串流輸出器
    • 持續讀取最新 BGR 影格並發布至 MediaMTX
    • 保留影像接收時間戳記並傳遞至串流輸出器
    • 支援自訂執行條件與影像讀取逾時處理
    • 使用 ROS2 Logger 輸出串流設定與執行狀態
    • 統一管理影像來源與串流輸出資源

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

# ROS2 Python API
from rclpy.node import Node
from rclpy.logging import get_logger

# 專案模組
from vision_core_pkg.framebuffer import BaseFrameBuffer
from vision_core_pkg.streaming import GStreamerStreamingOutput, StreamingConfig


# ------------------------------------------------------------------------------------ #
# ROS2 Logger
# ------------------------------------------------------------------------------------ #
log = get_logger("Streaming")


# ------------------------------------------------------------------------------------ #
# FrameBuffer RTSP 串流發布
# ------------------------------------------------------------------------------------ #
def run_streaming(
    source_factory: Callable[[], BaseFrameBuffer],
    *,
    server_url: str = StreamingConfig.server_url,
    server_fps: int = StreamingConfig.server_fps,
    server_bitrate: str = StreamingConfig.server_bitrate,
    keep_running: Callable[[], bool] = lambda: True,
) -> int:
    """
    持續讀取 FrameBuffer 最新影格並發布至 MediaMTX

    args:
        source_factory - 建立 FrameBuffer 影像來源的回呼函式
        server_url     - RTSP 串流發布位址
        server_fps     - 串流輸出影格率
        server_bitrate - 串流編碼位元率, 例如 500K / 2M / 4M
        keep_running   - 控制串流是否持續執行的回呼函式

    returns:
        int - 正常結束時回傳 0

    raises:
        Exception - 影像來源初始化或串流發布失敗
    """

    try:

        # --- 統一管理影像來源與串流資源 --- #
        with ExitStack() as resources:

            # --- 初始化 FrameBuffer 影像來源 --- #
            source: BaseFrameBuffer = source_factory()
            resources.callback(source.release)

            # --- 取得影像來源尺寸 --- #
            width, height = source.get_frame_size()

            log.info(f"影像來源已開啟, 解析度: {width}x{height}")

            # --- 初始化 GStreamer RTSP 串流輸出器 --- #
            output = GStreamerStreamingOutput(
                server_url=server_url,
                server_fps=server_fps,
                server_bitrate=server_bitrate,
            )

            # --- 註冊串流輸出資源釋放函式 --- #
            resources.callback(output.close)

            # --- 輸出串流執行資訊 --- #
            log.info(f"RTSP 串流輸出位址: {server_url}")
            log.info("開始發布影像, Ctrl+C 結束")

            # --- 持續讀取並發布最新影格 --- #
            while keep_running():

                # --- 讀取最新影格與接收時間戳記 --- #
                sample = source.read_with_timestamp(timeout=0.5)

                # --- 檢查影像讀取逾時 --- #
                if sample is None:

                    # 限制警告訊息輸出頻率, 避免大量重複訊息
                    log.warning(
                        "尚未收到新影格, 請檢查影像來源",
                        throttle_duration_sec=5.0,
                    )

                    continue

                # --- 取得 BGR 影格與接收時間戳記 --- #
                frame, received_ns = sample

                # --- 將影格與接收時間戳記傳遞至串流輸出器 --- #
                output.submit(
                    frame,
                    received_ns=received_ns,
                )

    # --- 處理使用者停止訊號 --- #
    except KeyboardInterrupt:
        log.info("收到停止訊號, 已停止串流")

    # --- 處理串流執行異常 --- #
    except Exception as exc:
        log.error(f"串流執行失敗: {exc}")
        raise

    return 0