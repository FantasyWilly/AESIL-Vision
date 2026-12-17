#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : vision_node.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 管理 ROS2 影像來源與輸出模式
    • 透過 ROS2 參數載入 FrameBuffer 與輸出設定
    • 透過 FrameBufferFactory 建立指定的影像來源
    • 支援 Streaming, Tee 與 ROS 三種影像輸出模式
    • 驗證影像來源與輸出模式的相容性
    • 支援 MediaMTX RTSP 串流發布
    • 支援 GStreamer SHM 多路影像分流
    • 統一管理 ROS2 節點生命週期與影像資源

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# ROS2 Python API
import rclpy
from rclpy.node import Node

# 專案模組
from vision_core_pkg.framebuffer_factory import FrameBufferFactory
from vision_core_pkg.streaming import StreamingConfig, GStreamerInit
from vision_core_pkg.tee import TeeConfig

from vision_pkg.streaming._framebuffer_streaming import run_streaming
from vision_pkg.tee._framebuffer_tee import run_tee


# ------------------------------------------------------------------------------------ #
# ROS2 影像來源與輸出節點
# ------------------------------------------------------------------------------------ #
class VisionNode(Node):
    """
    透過 ROS2 參數管理 FrameBuffer 影像來源與輸出模式

    支援影像來源:
        • v4l2      - V4L2 影像裝置
        • rtsp      - RTSP 影像串流
        • udp       - UDP RTP/H.264 影像串流
        • shm       - GStreamer SHM 影像串流
        • pi_mipi   - Raspberry Pi MIPI 相機

    支援輸出模式:
        • streaming - MediaMTX RTSP 串流發布
        • tee       - GStreamer SHM 多路影像分流
        • ros       - ROS2 原始影像發布
    """

    # ---------------------------- 初始化節點 ---------------------------- #
    def __init__(self) -> None:
        """初始化 ROS2 節點並載入影像來源設定"""

        super().__init__("vision_node")

        # --- 宣告影像來源與輸出模式參數 --- #
        self.declare_parameter("source_type", "v4l2")
        self.declare_parameter("mode", "streaming")

        # --- 讀取影像來源與輸出模式 --- #
        self.source_type = self.get_parameter("source_type").value
        self.mode = self.get_parameter("mode").value

        # --- 驗證輸出模式 --- #
        if self.mode not in ("streaming", "tee", "ros"):
            raise ValueError(f"不支援的模式: {self.mode}")

        # --- 驗證影像來源與輸出模式的相容性 --- #
        if self.source_type == "shm" and self.mode == "tee":
            raise ValueError("SHM 來源不支援 tee 模式, 請使用 streaming 或 ros")

        # --- 取得 FrameBuffer Config 類別 --- #
        config_cls = FrameBufferFactory.get_config(self.source_type)

        # --- 讀取並驗證 FrameBuffer 來源參數 --- #
        cfg = config_cls.from_node(self)

        # --- 轉換 FrameBuffer 建構參數 --- #
        self.source_options = cfg.to_kwargs()

    # ---------------------------- 執行輸出模式 ---------------------------- #
    def run(self) -> None:
        """
        依據指定的輸出模式執行影像處理流程

        功能總覽:
            • streaming - 將影像發布至 MediaMTX
            • tee       - 將影像分流至多個 SHM Socket
        """

        # --- 選擇影像輸出模式 --- #
        if self.mode == "streaming":
            self._run_streaming()
        elif self.mode == "tee":
            self._run_tee()
        else:
            self._run_ros()

    # ---------------------------- MediaMTX 串流模式 ---------------------------- #
    def _run_streaming(self) -> None:
        """
        建立 FrameBuffer 影像來源並發布 RTSP 串流至 MediaMTX

        功能總覽:
            • 載入 ROS2 串流輸出參數
            • 驗證 RTSP 發布網址, 影格率與編碼位元率
            • 避免 RTSP 輸入與輸出網址相同
            • 透過 FrameBufferFactory 建立影像來源
            • 透過共用串流模組持續發布最新影格
        """

        # --- 初始化 GStreamer --- #
        GStreamerInit.check_gstreamer()

        # --- 讀取串流輸出參數 --- #
        cfg = StreamingConfig.from_node(self)

        # --- 避免 RTSP 輸入與輸出網址相同 --- #
        if self.source_options.get("src_url") == cfg.server_url:
            raise ValueError("RTSP 輸入與輸出網址不可相同")

        # --- 建立影像來源並啟動 MediaMTX 串流 --- #
        run_streaming(
            lambda: FrameBufferFactory.create(
                self.source_type,
                **self.source_options,
            ),
            server_url=cfg.server_url,
            server_fps=cfg.server_fps,
            server_bitrate=cfg.server_bitrate,
            keep_running=rclpy.ok,
        )

    # ---------------------------- SHM 影像分流模式 ---------------------------- #
    def _run_tee(self) -> None:
        """
        建立 FrameBuffer 影像來源並分流至多個 SHM Socket

        功能總覽:
            • 載入 ROS2 SHM 分流輸出參數
            • 透過 FrameBufferFactory 建立影像來源
            • 取得實際影像尺寸
            • 透過共用 SHM 分流模組持續發布最新影格
        """

        # --- 讀取 SHM 分流輸出參數 --- #
        cfg = TeeConfig.from_node(self)

        paths = cfg.output_paths
        size = cfg.shm_size

        # --- 複製 FrameBuffer 建構參數 --- #
        options = self.source_options.copy()

        # --- 初始化 FrameBuffer 影像來源 --- #
        source = FrameBufferFactory.create(
            self.source_type,
            **options,
        )

        try:

            # --- 取得實際影像尺寸 --- #
            width, height = source.get_frame_size()


        except BaseException:

            # --- 取得影像尺寸失敗時釋放 FrameBuffer 資源 --- #
            source.release()
            raise

        # --- 啟動 GStreamer SHM 影像分流 --- #
        run_tee(
            framebuffer=source,
            width=width,
            height=height,
            paths=paths,
            shm_size=size,
            keep_running=rclpy.ok,
        )

    # ---------------------------- ROS2 影像發布模式 ---------------------------- #
    def _run_ros(self) -> None:
        from vision_pkg.ros._framebuffer_ros import run_ros

        # --- 讀取 ROS2 影像輸出參數 --- #
        self.declare_parameter("image_topic", "/raw/image")
        self.declare_parameter("frame_id", "camera_optical_frame")

        run_ros(
            self,
            lambda: FrameBufferFactory.create(
                self.source_type, **self.source_options,
            ),
            image_topic=self.get_parameter("image_topic").value,
            frame_id=self.get_parameter("frame_id").value,
        )


# ------------------------------------------------------------------------------------ #
# ROS2 節點執行入口
# ------------------------------------------------------------------------------------ #
def main(args: list[str] | None = None) -> None:
    """
    初始化 ROS2 執行環境並啟動 VisionNode

    args:
        args - ROS2 命令列參數, None 表示使用預設命令列參數

    功能總覽:
        • 初始化 ROS2 執行環境
        • 建立並執行 VisionNode
        • 處理使用者停止訊號
        • 釋放 ROS2 節點與執行環境
    """

    # --- 初始化 ROS2 執行環境 --- #
    rclpy.init(args=args)

    # --- 初始化 ROS2 節點物件 --- #
    node = None

    try:

        # --- 建立 ROS2 VisionNode --- #
        node = VisionNode()

        # --- 執行指定影像輸出模式 --- #
        node.run()

    except KeyboardInterrupt:
        pass

    finally:

        # --- 釋放 ROS2 節點 --- #
        if node is not None:
            node.destroy_node()

        # --- 關閉 ROS2 執行環境 --- #
        if rclpy.ok():
            rclpy.shutdown()