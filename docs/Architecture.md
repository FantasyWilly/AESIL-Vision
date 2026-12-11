# <div align="center">AESIL - Vision 架構</div>

## <div align="center">目錄與檔案用途</div>

> ★ AESIL-Vision 負責讀取影像來源, 並將影像輸出為 RTSP 串流, SHM 分流或 ROS2 話題

```text
AESIL-Vision/
|
|-- vision_core_pkg/                        # 影像核心功能包, 提供來源, 串流, 分流與錄影元件
|   |
|   `-- vision_core_pkg/                    # Python 模組目錄
|   |   |-- framebuffer_config.py           # 各影像來源的參數設定, ROS2 參數讀取與驗證
|   |   |-- framebuffer_factory.py          # 統一來源名稱與類別對應, 建立指定 FrameBuffer
|   |   |-- framebuffer.py                  # 讀取與暫存最新影格, 提供尺寸, 時間戳記與釋放介面
|   |   |-- streaming.py                    # RTSP 串流設定與輸出, 提供 GStreamer / FFmpeg 實作
|   |   |-- tee.py                          # SHM 分流設定與輸出, 將影格送到多個 Socket
|   |   |-- recording.py                    # 錄影設定與背景 MP4 寫入
|   |   `-- h264_sei.py                     # H.264 SEI 建立與解析, 攜帶影格序號與接收時間
|
`-- vision_pkg/                             # 影像應用功能包, 組裝核心元件並提供 ROS2 啟動入口
    |
    `-- vision_pkg/                         # Python 模組目錄
    |   |-- vision_node.py                  # 主入口, 讀取來源與模式並選擇對應處理流程
    |   |-- streaming/
    |   |   `-- _framebuffer_streaming.py   # FrameBuffer -> GStreamer 串流輸出 -> MediaMTX
    |   |-- tee/
    |   |   `-- _framebuffer_tee.py         # FrameBuffer -> Tee -> 多個 SHM Socket
    |   `-- ros/
    |       `-- _framebuffer_ros.py         # FrameBuffer -> sensor_msgs/Image -> ROS2 話題
    |
    |-- launch/
    |   |-- vision.launch                   # 對外啟動入口, 傳入來源, 模式與 YAML 路徑
    |   `-- node.launch                     # 載入 YAML 並啟動 vision_node
    |
    `-- config/
        |-- source.yaml                     # V4L2, RTSP, UDP, SHM, Pi MIPI 的來源參數
        `-- mode.yaml                       # Streaming, Tee 與 ROS 輸出參數
```
---


## <div align="center">執行流程</div>

```text
vision.launch
    |
    v
node.launch + source.yaml + mode.yaml
    |
    v
vision_node.py
    |
    |-- source -> FrameBufferFactory -> 對應 Config 與 FrameBuffer
    |
    `-- mode
        |-- streaming -> _framebuffer_streaming.py -> MediaMTX RTSP
        |-- tee       -> _framebuffer_tee.py       -> SHM Sockets
        `-- ros       -> _framebuffer_ros.py       -> /raw/image
```
---