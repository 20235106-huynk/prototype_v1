# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["requests", "setuptools", "vastai==1.15.1"]
# ///
"""Bật, xem và tắt máy GPU chạy giọng đọc và đọc chữ. Cần VAST_API_KEY.

uv run --env-file .env infra/vast/gpu.py up | status | down    (hoặc make gpu-up, ...)
"""

import argparse
import hashlib
import hmac
import os
import sys
import tempfile
import time

import requests
from vastai import VastAI

IMAGE = "ghcr.io/20235106-huynk/lecture-gpu-worker"
# Mã commit của image đã thử trên máy thật. Đổi image thì thử bằng --tag trước rồi mới sửa ở đây.
IMAGE_TAG = "bdf565f2902ddcc41135f4d0ed86010a02c1d8e6"
DISK_GB = 50
START_TIMEOUT_SEC = 25 * 60

# Nhãn, cổng và cách tính khóa phải khớp với apps/api/app/core/vast.py.
LABEL = "lecture-gpu"
PORTS = {"giọng đọc": 3001, "đọc chữ": 3002}

# Máy đã được Vast xác minh, một GPU từ 16 GB, driver đủ mới cho image, mạng đủ nhanh để tải image.
MAX_USD_PER_HOUR = 0.45
SEARCH = (
    "verified=True rentable=True rented=False num_gpus=1 gpu_ram>=15 cpu_arch=amd64"
    " cuda_vers>=12.9 cpu_cores_effective>=6 reliability>=0.99 inet_down>=1000"
    f" direct_port_count>=2 dph_total<={MAX_USD_PER_HOUR}"
    " gpu_name in [RTX_A4000,RTX_A4500,RTX_A5000,RTX_3090,RTX_4060_Ti,RTX_4080,RTX_4090]"
)


def machine_key(api_key: str) -> str:
    return hmac.new(api_key.encode(), LABEL.encode(), hashlib.sha256).hexdigest()


def machines(vast: VastAI) -> list[dict]:
    return [m for m in vast.show_instances() if m.get("label") == LABEL]


def rent(vast: VastAI, tag: str, idle_minutes: int, key: str) -> None:
    offers = vast.search_offers(query=SEARCH, storage=DISK_GB, order="dph_total", limit=10)
    env = {f"-p {port}:{port}": "1" for port in PORTS.values()}
    env |= {"WORKER_TOKEN": key, "IDLE_MINUTES": str(idle_minutes)}
    for offer in offers:
        try:
            vast.create_instance(
                id=offer["id"], image=f"{IMAGE}:{tag}", disk=DISK_GB, env=env, label=LABEL,
                runtype="args", args=["bash", "/app/common/start.sh"], cancel_unavail=True,
            )  # fmt: skip
        except requests.HTTPError as error:
            # 4xx là máy vừa có người khác thuê. Lỗi khác thì không chắc đã thuê hay chưa.
            if error.response.status_code >= 500:
                raise
            continue
        price = offer["dph_total"]
        print(f"Đã thuê {offer['gpu_name']}, {offer['geolocation']}, {price:.3f} USD mỗi giờ.")
        return
    sys.exit("Không có máy nào đạt yêu cầu lúc này, thử lại sau ít phút.")


def is_ready(machine: dict, port: int, key: str, ca_file: str) -> bool:
    mapped = (machine.get("ports") or {}).get(f"{port}/tcp")
    if machine.get("actual_status") != "running" or not mapped:
        return False
    url = f"https://{machine['public_ipaddr'].strip()}:{mapped[0]['HostPort']}/"
    headers = {"Authorization": f"Bearer {key}"}
    try:
        return requests.get(url, headers=headers, timeout=10, verify=ca_file).status_code == 200
    except requests.RequestException:
        return False


def ready_services(vast: VastAI, key: str) -> list[str]:
    found = machines(vast)
    if not found:
        sys.exit("Máy GPU đang tắt.")
    with tempfile.NamedTemporaryFile("w", suffix=".cer") as ca_file:
        # Chứng chỉ của máy do Vast ký.
        ca = requests.get("https://console.vast.ai/static/jvastai_root.cer", timeout=30)
        ca.raise_for_status()
        ca_file.write(ca.text)
        ca_file.flush()
        return [name for name, port in PORTS.items() if is_ready(found[0], port, key, ca_file.name)]


def up(vast: VastAI, key: str, tag: str, idle_minutes: int) -> None:
    if machines(vast):
        print("Đã có máy, không thuê thêm.")
        status(vast, key)
        return
    started = time.monotonic()
    try:
        rent(vast, tag, idle_minutes, key)
        print("Đang tải image và nạp model, thường mất khoảng 10 phút...")
        while len(ready_services(vast, key)) < len(PORTS):
            if time.monotonic() - started > START_TIMEOUT_SEC:
                raise TimeoutError
            time.sleep(10)
    except TimeoutError:
        print(vast.logs(machines(vast)[0]["id"], tail="60"))
        down(vast)
        sys.exit("Máy không sẵn sàng sau 25 phút nên đã trả. Log ở trên.")
    except BaseException:
        down(vast)  # bấm Ctrl+C hay lỗi giữa chừng thì không để máy chạy tính tiền
        raise
    minutes = (time.monotonic() - started) / 60
    print(
        f"Sẵn sàng sau {minutes:.0f} phút. Không có việc trong {idle_minutes} phút thì máy tự trả."
    )


def status(vast: VastAI, key: str) -> None:
    ready = ready_services(vast, key)
    machine = machines(vast)[0]
    print(
        f"{machine['gpu_name']}, {machine['dph_total']:.3f} USD mỗi giờ,"
        f" đã bật {machine['duration'] / 60:.0f} phút ({machine['actual_status']})."
    )
    for name in PORTS:
        print(f"- {name}: {'sẵn sàng' if name in ready else 'chưa sẵn sàng'}")


def down(vast: VastAI) -> None:
    for machine in machines(vast):
        vast.destroy_instance(machine["id"])
    for _ in range(10):
        if not machines(vast):
            print("Đã trả máy, không còn tính tiền.")
            return
        time.sleep(3)
    sys.exit("Máy CHƯA trả xong. Kiểm tra trên https://cloud.vast.ai/instances/")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bật, xem và tắt máy GPU trên Vast.ai.")
    parser.add_argument("command", choices=["up", "status", "down"])
    parser.add_argument("--tag", default=IMAGE_TAG, help="mã commit đầy đủ của image")
    parser.add_argument("--idle-minutes", type=int, default=60)
    args = parser.parse_args()
    if not (api_key := os.environ.get("VAST_API_KEY")):
        sys.exit("Thiếu VAST_API_KEY.")
    vast = VastAI(api_key=api_key)
    key = machine_key(api_key)
    match args.command:
        case "up":
            up(vast, key, args.tag, args.idle_minutes)
        case "status":
            status(vast, key)
        case "down":
            down(vast)


if __name__ == "__main__":
    main()
