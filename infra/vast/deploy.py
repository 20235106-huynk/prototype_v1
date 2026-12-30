# /// script
# requires-python = ">=3.11"
# dependencies = ["vastai==1.15.1"]
# ///
"""Tạo hoặc cập nhật endpoint trên Vast.ai: VAST_API_KEY=... uv run infra/vast/deploy.py <mã commit>

Chạy lại được nhiều lần: endpoint đã có thì cập nhật cấu hình và chuyển worker sang image mới.
"""

import argparse
import os
import sys

from vastai import VastAI

REGISTRY = "ghcr.io/20235106-huynk"
PORT = 3000

# Không giữ GPU chạy khi rảnh (min_load=0), chỉ giữ một worker ngủ: trả tiền ổ đĩa để lần sau khỏi
# tải lại image. Hai worker là trần chi phí, và để có máy thay khi máy đang ngủ bị người khác thuê.
SCALING = {
    "min_load": 0.0,
    "min_cold_load": 0.0,
    "cold_workers": 1,
    "cold_mult": 1.0,
    "max_workers": 2,
    "target_util": 0.9,
}
# Máy đã được Vast xác minh, một GPU, mạng đủ nhanh để tải image trong vài phút.
MACHINE = "num_gpus=1 gpu_ram>=15 reliability>=0.98 inet_down>=500 direct_port_count>=2"

ENDPOINTS = {
    "lecture-tts": {
        "image": "lecture-tts-worker",
        "search": f"{MACHINE} cuda_vers>=12.8",
        "disk": 20,
        "gpu_ram": 4,
        "scaling": {"max_queue_time": 120.0, "target_queue_time": 60.0, "inactivity_timeout": 60.0},
    },
    # Cả cuốn sách xếp hàng ở một máy đã nóng nhanh hơn chờ thêm một máy khởi động nguội.
    "lecture-ocr": {
        "image": "lecture-ocr-worker",
        "search": f"{MACHINE} cuda_vers>=12.9 cpu_cores_effective>=4",
        "disk": 30,
        "gpu_ram": 12,
        "scaling": {
            "max_queue_time": 600.0,
            "target_queue_time": 300.0,
            "inactivity_timeout": 60.0,
        },
    },
}


def deploy(vast: VastAI, name: str, commit: str) -> None:
    spec = ENDPOINTS[name]
    template = vast.create_template(
        name=name,
        image=f"{REGISTRY}/{spec['image']}",
        image_tag=commit,
        env=f"-p {PORT}:{PORT} -e WORKER_PORT={PORT}",
        runtype="args",
        disk_space=spec["disk"],
        private=True,
    )
    template_hash = template["template"]["hash_id"]

    options = SCALING | spec["scaling"]
    found = [e for e in vast.show_endpoints() if e["endpoint_name"] == name]
    if found:
        endpoint_id = found[0]["id"]
        vast.update_endpoint(endpoint_id, endpoint_name=name, **options)
    else:
        endpoint_id = vast.create_endpoint(endpoint_name=name, **options)["result"]

    group = {
        "endpoint_id": endpoint_id,
        "template_hash": template_hash,
        "search_params": spec["search"],
        "gpu_ram": spec["gpu_ram"],
    }
    groups = [g for g in vast.show_workergroups() if g["endpoint_id"] == endpoint_id]
    if groups:
        vast.update_workergroup(groups[0]["id"], **group)
        vast.update_workers(groups[0]["id"])
    else:
        vast.create_workergroup(**group)
    print(f"{name}: endpoint {endpoint_id}, {spec['image']}:{commit[:7]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo hoặc cập nhật endpoint trên Vast.ai.")
    parser.add_argument("commit", help="mã commit đầy đủ, cũng là tag của image")
    parser.add_argument("--only", choices=ENDPOINTS, help="chỉ làm một endpoint")
    args = parser.parse_args()
    if not (key := os.environ.get("VAST_API_KEY")):
        sys.exit("Thiếu VAST_API_KEY.")
    vast = VastAI(api_key=key)
    for name in [args.only] if args.only else ENDPOINTS:
        deploy(vast, name, args.commit)


if __name__ == "__main__":
    main()
