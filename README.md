# <div align="center">AESIL - Vision</div>

## <div align="center">Outline</div>

- [依賴項 (Dependencies)](#dependencies)
- [程式下載 (Downloads)](#downloads)
- [影像串流伺服器 (Stream Server)](#stream-server)
- [影像串流與分流 (Streaming or Tee or ROS)](#streaming-or-tee-or-ros)
- [使用說明 (Manual)](#manual)

## <div align="center">Dependencies</div>

> ★ 需要安裝 (Required)

```bash
# 更新安裝清單
sudo apt update
```

```bash
# 安裝 GStreamer 套件
sudo apt install -y \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav \
    gstreamer1.0-rtsp \
    python3-gi \
    python3-gst-1.0 \
    gir1.2-gstreamer-1.0 \
    gir1.2-gst-plugins-base-1.0
```
> ★ 選擇性安裝 (Option)

```bash
# 安裝 Pi Camera Lib 庫 (有 Raspberry Pi 才須安裝)
sudo apt install -y \
    python3-picamera2 \
    python3-libcamera
```

---

## <div align="center">Downloads</div>

*Step1* - 下載至 ROS2 的工作空間
```bash
cd ~/<your_workspace>/src
git clone https://github.com/FantasyWilly/AESIL-Vision.git
```
---

*Step2* - 編譯工作空間
```bash
cd ~/<your_workspace>
colcon build
source ~/.bashrc
```
---

## <div align="center">Stream-Server</div>

  ### [ 影像串流 ] - Mediamtx

  `官網連結:` [ Mediamtx 官方 Github  ](https://github.com/bluenviron/mediamtx)  
  `下載連結:` [ Mediamtx 官方 Release ](https://github.com/bluenviron/mediamtx/releases)

  - Linux

    ```bash
    # 建立資料夾
    mkdir -p ~/mediamtx

    # 下載 MediaMTX (範例)
    wget https://github.com/bluenviron/mediamtx/releases/download/v1.21.3/mediamtx_v1.21.3_linux_arm64.tar.gz

    # 解壓縮 (範例)
    tar -xzvf mediamtx_v1.21.3_linux_arm64.tar.gz -C ~/mediam
    ```

    ```bash
    cd ~/mediamtx
    ./mediamtx
    ```

  - Windows

    ```bash
    下載完直接點 .exe 執行檔
    ```

    ---

## <div align="center">Streaming or Tee or ROS</div>

  > 方法 1

  - *Step1* 將 vision.launch 複製至 HOME 底下

    ```bash
    cp ~/<your_path>/vision_pkg/launch/vision.launch ~/ 
    ```

  - *Step2* 修改 vision.launch 檔

    ```xml
    <arg name="source"  default="v4l2"      description="v4l2, rtsp, udp, shm, pi_mipi"/>
    <arg name="mode"    default="streaming" description="streaming or tee or ros"/>
    ```
    ---

  - *Step3* 開啟 launch 檔

    ```bash
    ros2 launch vision.launch
    ```
    ---

  > 方法 2

  - *範例 A* 

    ```bash
    ros2 launch vision_pkg vision.launch \
      source:=pi_mipi \
      mode:=tee \
    ```

  - *範例 B*

    ```bash
    ros2 launch vision_pkg vision.launch \
      source:=rtsp \
      source_config:=/<your_path>/source.yaml
    ```
    ---

  > 查看可修改參數

  ```bash
  ros2 launch vision_pkg vision.launch --show-args
  ```
  ---

## <div align="center">Manual</div>

  > ★ Architecture - [程式架構](docs/Architecture.md)
 
  ---