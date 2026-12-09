#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : tee.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 管理 GStreamer SHM 分流輸出參數
    • 支援透過 ROS2 參數載入 SHM 輸出設定
    • 驗證 SHM 輸出路徑, 影像尺寸與共享記憶體容量
    • 建立 GStreamer appsrc, tee 與多個 shmsink 輸出管線
    • 接收 BGR 影格並分流至多個 Socket
    • 使用獨立 Queue 避免各輸出分支累積過時影格
    • 監控 GStreamer 管線狀態並釋放相關資源

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
import os
from dataclasses import dataclass, field, fields

# 第三方套件
import numpy as np

# ROS2 Python API
from rclpy.node import Node


# ------------------------------------------------------------------------------------ #
# SHM 分流輸出參數管理
# ------------------------------------------------------------------------------------ #
@dataclass
class TeeConfig:
    """
    SHM 分流輸出參數設定

    args:
        output_paths - SHM 輸出 Socket 路徑列表
        shm_size     - 各 SHM 輸出的共享記憶體容量 (Bytes)
    """

    # --- SHM 輸出路徑 --- #
    output_paths: list[str] = field(
        default_factory=lambda: [
            "/tmp/streaming1.sock",
            "/tmp/streaming2.sock",
        ]
    )

    # --- SHM 共享記憶體容量 --- #
    shm_size: int = 64 * 1024 * 1024
    # ---------------------------- 驗證參數設定 ---------------------------- #
    def validate(self) -> None:
        self.output_paths = validate_shm_outputs(
            self.output_paths,
            1,
            1,
            self.shm_size,
        )

    # ---------------------------- 讀取 ROS2 參數 ---------------------------- #
    @classmethod
    def from_node(cls, node: Node) -> "TeeConfig":
        # --- 初始化預設參數 --- #
        defaults = cls()
        values = {}

        # --- 宣告並讀取 ROS2 參數 --- #
        for item in fields(cls):
            node.declare_parameter(
                item.name,
                getattr(defaults, item.name),
            )
            values[item.name] = node.get_parameter(item.name).value

        # --- 建立並驗證設定物件 --- #
        config = cls(**values)
        config.validate()
        log = node.get_logger().info
        log(f"[{cls.__name__}]")
        for item in fields(config):
            log(f"[Param] {item.name:<22}: {getattr(config, item.name)}")

        return config


# ------------------------------------------------------------------------------------ #
# SHM 輸出參數驗證
# ------------------------------------------------------------------------------------ #
def validate_shm_outputs(
    paths: list[str],
    width: int,
    height: int,
    shm_size: int,
) -> list[str]:
    """
    驗證 SHM 輸出路徑, 影像尺寸與共享記憶體容量

    args:
        paths    - SHM 輸出 Socket 路徑列表
        width    - 影像寬度
        height   - 影像高度
        shm_size - SHM 共享記憶體容量 (Bytes)

    returns:
        list[str] - 驗證後的 SHM 絕對路徑列表
    """

    # --- 檢查影像尺寸 --- #
    if not (1 <= width <= 8192 and 1 <= height <= 8192):
        raise ValueError("width / height 必須介於 1 到 8192")

    # --- 檢查共享記憶體容量 --- #
    if shm_size <= 0:
        raise ValueError("shm_size 必須大於 0")

    # --- 將輸出路徑轉換為絕對路徑 --- #
    paths = [os.path.abspath(path) for path in paths]

    # --- 檢查輸出路徑是否為空或重複 --- #
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("output_path 不可為空或重複")

    # --- 檢查各 SHM 輸出路徑 --- #
    for path in paths:

        # 避免覆蓋其他發送端或尚未清理的 Socket
        if os.path.lexists(path):
            raise ValueError(
                f"輸出路徑已存在: {path}, 請先確認舊發送端已停止"
            )

        # 確認 Socket 所在的目錄存在
        if not os.path.isdir(os.path.dirname(path)):
            raise ValueError(
                f"輸出目錄不存在: {os.path.dirname(path)}"
            )

    return paths


# ------------------------------------------------------------------------------------ #
# 建立 GStreamer SHM 分流管線
# ------------------------------------------------------------------------------------ #
def build_pipeline(
    width: int,
    height: int,
    output_path: list[str],
    shm_size: int,
) -> str:
    """
    建立 BGR appsrc -> tee -> 多個 shmsink 輸出管線

    args:
        width       - 影像寬度
        height      - 影像高度
        output_path - SHM 輸出 Socket 路徑列表
        shm_size    - SHM 共享記憶體容量 (Bytes)

    returns:
        str - GStreamer Pipeline 字串
    """

    # --- 將影像幀率轉換為 GStreamer Fraction 格式 --- #

    # --- 計算 BGR 影像記憶體對齊大小 --- #
    # 每個像素包含 3 Bytes, 每列資料以 4 Bytes 對齊
    stride = (width * 3 + 3) // 4 * 4

    # --- 計算 SHM 共享記憶體容量 --- #
    # 確保共享記憶體至少可容納 8 張影格的像素資料
    capacity = max(shm_size, stride * height * 8)

    # --- 建立 appsrc 與 tee 共用管線 --- #
    parts = [
        "appsrc name=source is-live=true format=time do-timestamp=true "
        "block=false max-buffers=1 max-bytes=0 max-time=0 "
        "leaky-type=downstream ! "
        f"video/x-raw,format=BGR,width={width},height={height},"
        f"framerate=0/1 ! tee name=t"
    ]

    # --- 依輸出路徑建立獨立 SHM 分流管線 --- #
    for index, path in enumerate(output_path):

        # 跳脫 Socket 路徑中的特殊字元
        escaped = path.replace("\\", "\\\\").replace('"', '\\"')

        # 每個分支使用獨立 Queue, 避免累積過時影格
        parts.append(
            f"t. ! queue name=branch_{index}_queue max-size-buffers=1 "
            "max-size-bytes=0 max-size-time=0 leaky=downstream ! "
            f'shmsink name=branch_{index}_sink socket-path="{escaped}" '
            f"shm-size={capacity} wait-for-connection=false "
            "sync=false async=false"
        )

    # --- 合併所有 GStreamer 管線 --- #
    return " ".join(parts)


# ------------------------------------------------------------------------------------ #
# 載入 GStreamer Python API
# ------------------------------------------------------------------------------------ #
def _load_gst():
    """延遲載入 GStreamer Python API"""

    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    return Gst


# ------------------------------------------------------------------------------------ #
# GStreamer SHM 分流輸出器
# ------------------------------------------------------------------------------------ #
class Tee:
    """
    使用 GStreamer 將 BGR 影格分流至多個 SHM Socket

    功能總覽:
        • 建立並啟動 GStreamer SHM 分流管線
        • 使用 appsrc 接收外部 BGR 影格
        • 使用 tee 將影格分流至多個 shmsink
        • 使用獨立 Queue 降低各分支的影像堆積
        • 處理 BGR 影格的記憶體對齊
        • 監控 GStreamer 錯誤與串流結束事件
        • 關閉 Pipeline 並釋放相關資源

    args:
        width        - 輸入影像寬度
        height       - 輸入影像高度
        output_paths - SHM 輸出 Socket 路徑列表
        shm_size     - SHM 共享記憶體容量 (Bytes)

    注意事項:
        • 僅供單一呼叫執行緒使用
        • 不負責建立或管理影像來源
        • SHM 僅傳輸像素資料, 不保留原始影格時間戳記
        • GStreamer 時間戳記由 appsrc 管線產生
    """

    # ---------------------------- 初始化 SHM 輸出器 ---------------------------- #
    def __init__(
        self,
        width: int,
        height: int,
        output_paths: list[str],
        shm_size: int = TeeConfig.shm_size,
    ) -> None:

        # --- 驗證 SHM 輸出參數 --- #
        paths = validate_shm_outputs(
            output_paths,
            width,
            height,
            shm_size,
        )

        # --- 初始化影像參數 --- #
        self.width = width
        self.height = height

        # --- 初始化 GStreamer 相關物件 --- #
        self._pipeline = None
        self._gst = _load_gst()

        # --- 建立 BGR 影格記憶體對齊緩衝區 --- #
        stride = (width * 3 + 3) // 4 * 4
        self._packed = np.zeros(
            (height, stride),
            dtype=np.uint8,
        )

        try:

            # --- 初始化 GStreamer --- #
            self._gst.init(None)

            # --- 建立 GStreamer SHM 分流管線 --- #
            self._pipeline = self._gst.parse_launch(
                build_pipeline(
                    width,
                    height,
                    paths,
                    shm_size,
                )
            )

            # --- 取得 appsrc 與 GStreamer Bus --- #
            self._source = self._pipeline.get_by_name("source")
            self._bus = self._pipeline.get_bus()

            if self._source is None or self._bus is None:
                raise RuntimeError("SHM 管線缺少 appsrc 或 bus")

            # --- 啟動 GStreamer Pipeline --- #
            state = self._pipeline.set_state(self._gst.State.PLAYING)

            if state == self._gst.StateChangeReturn.FAILURE:
                raise RuntimeError("GStreamer 無法啟動 SHM 管線")

        except BaseException:
            self.close()
            raise

    # ---------------------------- 檢查 GStreamer 狀態 ---------------------------- #
    def check_error(self) -> None:

        # --- 確認 Pipeline 尚未關閉 --- #
        if self._pipeline is None:
            raise RuntimeError("Tee 已關閉")

        # --- 取得 GStreamer 錯誤與串流結束事件 --- #
        message = self._bus.pop_filtered(
            self._gst.MessageType.ERROR | self._gst.MessageType.EOS
        )

        if message is not None:

            # --- 處理 GStreamer 錯誤事件 --- #
            if message.type == self._gst.MessageType.ERROR:
                error, debug = message.parse_error()
                raise RuntimeError(f"GStreamer: {error}, {debug}")

            # --- 處理串流提前結束事件 --- #
            raise RuntimeError("SHM 管線提前結束")

    # ---------------------------- 發送 BGR 影格 ---------------------------- #
    def submit(self, frame: np.ndarray) -> None:
        """
        將 BGR 影格送入 GStreamer 並分流至所有 SHM 輸出

        args:
            frame - uint8 BGR 影格, 尺寸為 (height, width, 3)
        """

        # --- 檢查 GStreamer 管線狀態 --- #
        self.check_error()

        # --- 驗證影格格式與尺寸 --- #
        if (
            frame.dtype != np.uint8
            or frame.shape != (self.height, self.width, 3)
        ):
            raise ValueError("影格必須為指定尺寸的 uint8 BGR")

        # --- 將 BGR 影格複製至記憶體對齊緩衝區 --- #
        self._packed[:, :self.width * 3] = frame.reshape(
            self.height,
            self.width * 3,
        )

        # --- 建立 GStreamer Buffer --- #
        buffer = self._gst.Buffer.new_wrapped(
            self._packed.tobytes()
        )

        # --- 設定影格持續時間 --- #

        # --- 將影格送入 appsrc --- #
        result = self._source.emit("push-buffer", buffer)

        if result != self._gst.FlowReturn.OK:
            raise RuntimeError("GStreamer 無法送入 SHM 影格")

    # ---------------------------- 釋放 GStreamer 資源 ---------------------------- #
    def close(self) -> None:

        if self._pipeline is not None:

            # --- 清除 Pipeline 物件參考 --- #
            pipeline, self._pipeline = self._pipeline, None

            # --- 停止 GStreamer Pipeline --- #
            pipeline.set_state(self._gst.State.NULL)
