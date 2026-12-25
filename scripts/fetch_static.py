# -*- coding: utf-8 -*-
"""
fetch_static.py —— 下载 3D 仪表板所需的第三方 Three.js 静态资源到 static/
=====================================================================
说明：
  three.module.js 与 OrbitControls.js 为体积较大的第三方库，不随源码仓库提交，
  首次运行或离线演示前，先执行本脚本把它们下载到工程 static/ 目录：

      python scripts/fetch_static.py

下载完成后即可由 Flask 在 /static/ 路径下本地提供，演示环境无需访问外网。
版本固定为 three r160，与 dashboard.py 中的 importmap / 导入路径保持一致。
"""

import os
import urllib.request

import config

# 固定版本的 CDN 地址（jsdelivr 与 unpkg 均可，这里使用 jsdelivr）
SOURCES = {
    "three.module.js":
        "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
    "OrbitControls.js":
        "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/controls/OrbitControls.js",
}

STATIC_DIR = os.path.join(config.BASE_DIR, "static")


def main() -> None:
    os.makedirs(STATIC_DIR, exist_ok=True)
    for name, url in SOURCES.items():
        dst = os.path.join(STATIC_DIR, name)
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            print(f"[static] 已存在，跳过: {name}")
            continue
        print(f"[static] 下载 {name} <- {url}")
        urllib.request.urlretrieve(url, dst)
        print(f"[static] 完成: {dst} ({os.path.getsize(dst)} 字节)")
    print("[static] 静态资源就绪，可启动仪表板。")


if __name__ == "__main__":
    main()
