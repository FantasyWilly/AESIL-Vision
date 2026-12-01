#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : framebuffer_config.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 各影像來源的 ROS2 參數設定
    • 共用 ROS2 參數宣告與讀取
    • 共用影像來源參數驗證
    • 輸出影像來源設定資訊

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
from dataclasses import asdict, dataclass, field, fields
import math

# ROS2 Python API
from rclpy.node import Node


# ------------------------------------------------------------------------------------ #
# 影像來源共用參數管理
# ------------------------------------------------------------------------------------ #
@dataclass
class BaseFrameBufferConfig:
    """
    影像來源共用參數設定

    args:
        • open_timeout - 影像來源開啟逾時時間
        • retry        - 影像來源啟動重試次數
    """

    # --- 共用參數 --- #
    open_timeout: float = 5.0
    retry: int = 1

    # ----------------------- 轉換 FrameBuffer 建構參數 ----------------------- #
    def to_kwargs(self) -> dict:
        self.validate()

        # --- 轉換設定物件為 Dictionary --- #
        options = asdict(self)

        # --- 轉換名稱並調整共用參數順序 --- #
        options["timeout"] = options.pop("open_timeout")
        options["retry"] = options.pop("retry")

        return options

    # ---------------------------- 讀取 ROS2 參數 ---------------------------- #
    @classmethod
    def from_node(cls, node: Node):

        # --- 宣告並讀取 ROS2 參數 --- #
        values = {}
        defaults = cls()

        for item in fields(cls):
            default = getattr(defaults, item.name)

            if isinstance(default, dict):

                # ROS2 用點號參數對應 YAML 的巢狀設定
                values[item.name] = {}

                for key, value in default.items():
                    name = f"{item.name}.{key}"
                    node.declare_parameter(name, value)
                    values[item.name][key] = node.get_parameter(name).value

            else:
                node.declare_parameter(item.name, default)
                values[item.name] = node.get_parameter(item.name).value

        # --- 建立並驗證設定物件 --- #
        config = cls(**values)
        config.validate()

        # --- 調整共用參數輸出順序 --- #
        options = asdict(config)
        options["open_timeout"] = options.pop("open_timeout")
        options["retry"] = options.pop("retry")

        # --- 輸出參數設定資訊 --- #
        log = node.get_logger().info

        log(f"[{cls.__name__}]")

        for name, value in options.items():
            log(f"[Param] {name:<22}: {value}")

        log("-" * 73)

        return config

    # ---------------------------- 共用參數驗證 ---------------------------- #
    def validate(self) -> None:

        # --- 驗證影像來源開啟逾時時間 --- #
        if (isinstance(self.open_timeout, bool)
                or not math.isfinite(self.open_timeout)
                or self.open_timeout <= 0):
            raise ValueError("open_timeout 必須為有限正數")

        # --- 驗證影像來源重試次數 --- #
        minimum = 0 if isinstance(self, PiMIPIFrameBufferConfig) else 1

        if type(self.retry) is not int or self.retry < minimum:
            raise ValueError(f"retry 必須為至少 {minimum} 的整數")

    # ---------------------------- 驗證影像尺寸 ---------------------------- #
    @staticmethod
    def _validate_size(width: int, height: int) -> None:

        # --- 驗證影像寬度 --- #
        if type(width) is not int or width <= 0:
            raise ValueError("src_width 必須為正整數")

        # --- 驗證影像高度 --- #
        if type(height) is not int or height <= 0:
            raise ValueError("src_height 必須為正整數")

    # ---------------------------- 驗證影像 FPS ---------------------------- #
    @staticmethod
    def _validate_fps(fps: float) -> None:

        # --- 驗證相機影格率 --- #
        if (isinstance(fps, bool)
                or not isinstance(fps, (int, float))
                or not math.isfinite(fps)
                or not 0 < fps <= 1_000_000):
            raise ValueError("src_fps 必須大於 0 且不超過 1000000")


# ------------------------------------------------------------------------------------ #
# V4L2 Webcam / HDMI 影像來源參數
# ------------------------------------------------------------------------------------ #
@dataclass
class V4L2FrameBufferConfig(BaseFrameBufferConfig):
    """
    V4L2 影像來源參數設定

    args:
        • device     - V4L2 相機裝置路徑
        • src_width  - 影像寬度
        • src_height - 影像高度
        • src_fps    - 相機影格率
        • src_fourcc - 相機影像格式
    """

    device: str = "/dev/video0"
    src_width: int = 1280
    src_height: int = 720
    src_fps: float = 30.0
    src_fourcc: str = "MJPG"

    # ---------------------------- 驗證 V4L2 參數 ---------------------------- #
    def validate(self) -> None:
        super().validate()

        # --- 驗證 V4L2 裝置路徑 --- #
        self.device = self.device.strip()

        if not self.device:
            raise ValueError("device 不可為空")

        # --- 驗證影像尺寸 --- #
        self._validate_size(self.src_width, self.src_height)

        # --- 驗證相機影格率 --- #
        self._validate_fps(self.src_fps)

        # --- 驗證相機影像格式 --- #
        self.src_fourcc = self.src_fourcc.strip().upper()

        if self.src_fourcc not in (
            "MJPG", "YUYV", "YUY2", "UYVY", "NV12",
        ):
            raise ValueError("不支援的 src_fourcc")


# ------------------------------------------------------------------------------------ #
# RTSP 影像來源參數
# ------------------------------------------------------------------------------------ #
@dataclass
class RTSPFrameBufferConfig(BaseFrameBufferConfig):
    """
    RTSP 影像來源參數設定

    args:
        • src_url - RTSP 影像來源網址
    """

    src_url: str = "rtsp://192.168.144.108"

    # ---------------------------- 驗證 RTSP 參數 ---------------------------- #
    def validate(self) -> None:
        super().validate()

        # --- 驗證 RTSP 來源網址 --- #
        self.src_url = self.src_url.strip()

        if not self.src_url.startswith(("rtsp://", "rtsps://")):
            raise ValueError("src_url 必須為 RTSP 或 RTSPS 網址")


# ------------------------------------------------------------------------------------ #
# UDP 影像來源參數
# ------------------------------------------------------------------------------------ #
@dataclass
class UDPFrameBufferConfig(BaseFrameBufferConfig):
    """
    UDP 影像來源參數設定

    args:
        • udp_host - UDP 接收端綁定位址
        • udp_port - UDP 接收連接埠
    """

    udp_host: str = "127.0.0.1"
    udp_port: int = 5600

    # ---------------------------- 驗證 UDP 參數 ---------------------------- #
    def validate(self) -> None:
        super().validate()

        # --- 驗證 UDP 位址 --- #
        self.udp_host = self.udp_host.strip()

        if not self.udp_host:
            raise ValueError("udp_host 不可為空")

        # --- 驗證 UDP 連接埠 --- #
        if type(self.udp_port) is not int or not 1 <= self.udp_port <= 65535:
            raise ValueError("udp_port 必須介於 1 到 65535")


# ------------------------------------------------------------------------------------ #
# SHM 影像來源參數
# ------------------------------------------------------------------------------------ #
@dataclass
class SHMFrameBufferConfig(BaseFrameBufferConfig):
    """
    SHM 影像來源參數設定

    args:
        • src_path   - SHM Socket 來源路徑
        • src_width  - 影像寬度
        • src_height - 影像高度
    """

    src_path: str = "/tmp/streaming.sock"
    src_width: int = 1280
    src_height: int = 720

    # ---------------------------- 驗證 SHM 參數 ---------------------------- #
    def validate(self) -> None:
        super().validate()

        # --- 驗證 SHM Socket 路徑 --- #
        self.src_path = self.src_path.strip()

        if not self.src_path:
            raise ValueError("src_path 不可為空")

        # --- 驗證影像尺寸 --- #
        self._validate_size(self.src_width, self.src_height)


# ------------------------------------------------------------------------------------ #
# Raspberry Pi MIPI 相機參數
# ------------------------------------------------------------------------------------ #
@dataclass
class PiMIPIFrameBufferConfig(BaseFrameBufferConfig):
    """
    Raspberry Pi MIPI 相機參數設定

    args:
        • camera_num        - MIPI 相機編號
        • src_width         - 影像寬度
        • src_height        - 影像高度
        • src_fps           - 相機影格率
        • camera_controls   - 相機可選參數
    """

    camera_num: int = 0
    src_width: int = 1280
    src_height: int = 720
    src_fps: float = 30.0

    camera_controls: dict = field(default_factory=lambda: {
        "AeEnable": True,
        "AwbEnable": True,
        "Brightness": 0.0,
        "Contrast": 1.0,
        "Saturation": 1.0,
        "Sharpness": 1.0,
    })

    # ---------------------------- 驗證 MIPI 參數 ---------------------------- #
    def validate(self) -> None:
        super().validate()

        # --- 驗證 MIPI 相機編號 --- #
        if type(self.camera_num) is not int or self.camera_num < 0:
            raise ValueError("camera_num 必須為非負整數")

        # --- 驗證影像尺寸 --- #
        self._validate_size(self.src_width, self.src_height)

        # --- 驗證相機影格率 --- #
        self._validate_fps(self.src_fps)
