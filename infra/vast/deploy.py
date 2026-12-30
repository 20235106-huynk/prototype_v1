# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["vastai==1.15.1", "setuptools"]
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

# Không giữ GPU chạy khi rảnh (min_load=0), chỉ giữ hai worker ngủ: trả tiền ổ đĩa để lần sau khỏi
# tải lại image. Một worker là không đủ: người khác thuê mất GPU của máy đó thì Vast vẫn tính nó là
# đủ công suất và không thuê máy thay (đã gặp ngày 30/12/2026, phải chờ gần 13 phút).
SCALING = {
    "min_load": 0.0,
    "min_cold_load": 0.0,
    "cold_workers": 2,
    "cold_mult": 1.0,
    "max_workers": 3,
    "target_util": 0.9,
}
# Máy đã được Vast xác minh, một GPU, mạng đủ nhanh để tải image trong vài phút. Image chỉ có bản
# amd64. Máy có CUDA thấp hơn mức cần thì model có thể tắt ngay khi nạp, nên phải lọc.
GPUS = "RTX_A4000,RTX_A4500,RTX_A5000,RTX_3090,RTX_4060_Ti,RTX_4080,RTX_4090"
MACHINE = (
    "num_gpus=1 gpu_ram>=15 cpu_arch=amd64 reliability>=0.98 inet_down>=500 direct_port_count>=2"
    f" gpu_name in [{GPUS}]"
)

ENDPOINTS = {
    "lecture-tts": {
        "image": "lecture-tts-worker",
        "search": f"{MACHINE} cuda_vers>=12.8 dph_total<=0.45",
        "disk": 20,
        "gpu_ram": 4,
        "scaling": {"max_queue_time": 120.0, "target_queue_time": 60.0, "inactivity_timeout": 60.0},
    },
    # Cả cuốn sách xếp hàng ở một máy đã nóng nhanh hơn chờ thêm một máy khởi động nguội.
    "lecture-ocr": {
        "image": "lecture-ocr-worker",
        "search": f"{MACHINE} cuda_vers>=12.9 cpu_cores_effective>=4 dph_total<=0.6",
        "disk": 30,
        "gpu_ram": 12,
        "scaling": {
            "max_queue_time": 600.0,
            "target_queue_time": 300.0,
            "inactivity_timeout": 60.0,
        },
    },
}


def find_or_create_template(vast: VastAI, name: str, image: str, commit: str) -> str:
    """Template cho Vast biết chạy image nào. Đã có đúng image đó thì dùng lại."""
    for template in vast.search_templates({"name": {"eq": name}}):
        if (template["image"], template["tag"]) == (image, commit) and template["private"]:
            return template["hash_id"]
    created = vast.create_template(
        name=name,
        image=image,
        image_tag=commit,
        env=f"-p {PORT}:{PORT} -e WORKER_PORT={PORT}",
        runtype="args",
        disk_space=ENDPOINTS[name]["disk"],
    )
    return created["template"]["hash_id"]


def deploy(vast: VastAI, name: str, commit: str) -> None:
    spec = ENDPOINTS[name]
    template_hash = find_or_create_template(vast, name, f"{REGISTRY}/{spec['image']}", commit)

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
