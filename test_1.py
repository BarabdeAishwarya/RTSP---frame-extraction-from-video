#!/usr/bin/env python3
"""
Spawn 10 FFmpeg processes -> Push RTSP -> MediaMTX handles routing.
Uses multiprocessing (one process per video)
"""

import subprocess
import multiprocessing as mp
import time
from pathlib import Path
import yaml
import os
import signal

# ---------------- CONFIG ----------------
MEDIAMTX_EXE = Path(r"C:\Users\Dell\OneDrive\Desktop\Elansol_tech\cctv_vedios\mediamtx\mediamtx.exe")
FFMPEG_EXE   = Path(r"C:\ffmpeg-8.0.1-essentials_build\bin\ffmpeg.exe")

VIDEO_DIR    = Path(r"C:\Users\Dell\OneDrive\Desktop\Elansol_tech\cctv_vedios\videos1")
VIDEO_COUNT  = 30

YAML_FILE    = Path("config1.yaml")
RTSP_LIST    = Path("rtsp_list1.txt")
# ----------------------------------------


# ------------ Generate 10 RTSP paths ------------
def generate_mediamtx_yaml(yaml_path: Path, count: int):
    config = {"paths": {}}
    rtsp_urls = []

    for i in range(1, count + 1):
        cam = f"cam{i}"
        config["paths"][cam] = {}  # no runOnInit
        rtsp_urls.append(f"rtsp://192.168.0.37:8554/{cam}")

    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, sort_keys=False)

    # write rtsp list
    with open(RTSP_LIST, "w") as f:
        f.write("\n".join(rtsp_urls))

    print(f"Generated config.yaml + rtsp_list.txt for {count} streams")
    return rtsp_urls


# ------------ Worker: FFmpeg streamer ------------
def ffmpeg_worker(video_path: str, ffmpeg_exe: str, output_rtsp: str):
    cmd = [
        ffmpeg_exe,
        "-re", "-stream_loop", "-1",
        "-i", video_path,

        "-an",          # 🔥 Disable audio completely
        "-c:v", "copy", # Video only
        "-f", "rtsp",

        output_rtsp
    ]

    print(f"[FFMPEG START] → {output_rtsp}")
    subprocess.run(cmd)
    print(f"[FFMPEG STOP]  → {output_rtsp}")



# ------------ Start MediaMTX server ------------
def start_mediamtx(exe: Path, yaml: Path):
    print("Starting MediaMTX...")
    proc = subprocess.Popen([str(exe), str(yaml)])
    time.sleep(2)
    return proc


# ------------ Main ------------
def main():
    # pick 10 videos from folder
    all_videos = sorted(VIDEO_DIR.glob("*.mp4"))
    if len(all_videos) < VIDEO_COUNT:
        print("Not enough MP4 files in folder")
        return

    videos = all_videos[:VIDEO_COUNT]

    # 1. Generate YAML (no ffmpeg in YAML)
    rtsp_links = generate_mediamtx_yaml(YAML_FILE, VIDEO_COUNT)

    # 2. Start MediaMTX
    mediamtx_proc = start_mediamtx(MEDIAMTX_EXE, YAML_FILE)

    # 3. Start multiprocessing workers
    workers = []
    for vid, rtsp_out in zip(videos, rtsp_links):
        p = mp.Process(
            target=ffmpeg_worker,
            args=(str(vid), str(FFMPEG_EXE), rtsp_out),
            daemon=True
        )
        p.start()
        workers.append(p)
        time.sleep(0.2)

    print("\n🎥 **All 10 FFmpeg streaming processes started**")
    print("Open these in VLC or OpenCV:")
    for url in rtsp_links:
        print("   →", url)

    print("\nPress Ctrl+C to stop all.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping everything...")

    # Kill FFmpeg workers
    for p in workers:
        p.terminate()
        p.join()

    # Kill MediaMTX
    mediamtx_proc.terminate()
    print("Shutdown complete.")


if __name__ == "__main__":
    mp.set_start_method("spawn")
    main()
