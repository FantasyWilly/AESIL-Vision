#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _framebuffer_ros.py
Author  : FantasyWilly
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 透過 FrameBuffer 讀取最新 BGR 影格
    • 發布 sensor_msgs/Image 至 ROS2 話題
    • 使用 ROS 時鐘填入發布時間, 支援 use_sim_time
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
from array import array
from contextlib import ExitStack
from typing import Callable

# ROS2 Python API
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image

# 專案模組
from vision_core_pkg.framebuffer import BaseFrameBuffer


# ------------------------------------------------------------------------------------ #
# FrameBuffer 影像發布至 ROS2
# ------------------------------------------------------------------------------------ #
def run_ros(
    node: Node,
    source_factory: Callable[[], BaseFrameBuffer],
    image_topic: str = "/raw/image",
    frame_id: str = "camera_optical_frame",
) -> None:

    with ExitStack() as resources:
        # --- 建立影像發布器 --- #
        publisher = node.create_publisher(Image, image_topic, qos_profile_sensor_data)
        resources.callback(node.destroy_publisher, publisher)

        # --- 建立影像來源 --- #
        source = source_factory()
        resources.callback(source.release)

        # --- 讀取最新影格並發布 --- #
        def publish_frame() -> None:
            sample = source.read_with_timestamp(timeout=0.0)
            if sample is None:
                return
            frame, _ = sample
            message = Image()
            message.height, message.width = frame.shape[:2]
            message.encoding = "bgr8"
            message.is_bigendian = 0
            message.step = message.width * 3

            # 使用 uint8 陣列, 避免 ROS 訊息逐位元組檢查.
            data = array("B")
            data.frombytes(frame.tobytes())
            message.data = data
            message.header.stamp = node.get_clock().now().to_msg()
            message.header.frame_id = frame_id
            publisher.publish(message)

        # --- 使用 ROS2 Executor 處理計時器與時鐘消息 --- #
        timer = node.create_timer(0.01, publish_frame)
        resources.callback(node.destroy_timer, timer)
        node.get_logger().info(f"ROS image: topic={image_topic}, frame_id={frame_id}")
        rclpy.spin(node)
