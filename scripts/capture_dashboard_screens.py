# -*- coding: utf-8 -*-
"""
capture_dashboard_screens.py —— 生成仪表板两态截图（评分 F 交付素材）
=====================================================================
在本地离线构造两类状态数据，复用 Dashboard 的渲染逻辑，
合成「工厂布局 + 传感器趋势 + 工单进度」一张整图：
  - dashboard_normal.png：全部设备正常运行（点位绿色）；
  - dashboard_alarm.png  ：单台设备告警（点位红色，温度/振动超限，已被禁用）。

输出目录：docs/screenshots/
后续报告 PDF 与录屏可直接引用这两张图。
"""

import os
import sys
import random
import base64
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
from models import build_initial_equipment, default_work_orders  # noqa: E402
import process_optimize  # noqa: E402
import priority_optimize  # noqa: E402
import warehouse_optimize  # noqa: E402
import csv_io  # noqa: E402
from dashboard import Dashboard  # noqa: E402

# 中文字体
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

random.seed(42)
np.random.seed(42)

# 工单进度（与 schedule.csv 优先级顺序对应，演示用）
ORDER_PROGRESS = {
    "WO-1003": 0.92, "WO-1004": 0.65,
    "WO-1002": 0.38, "WO-1001": 0.16,
}


class _FakeHandler:
    """离线占位 handler，接口与 MqttHandler.get_latest 对齐。"""

    def __init__(self, readings):
        self._readings = readings

    def get_latest(self):
        return self._readings


def _decode_b64_png(b64: str) -> np.ndarray:
    img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
    return np.asarray(img)


def _fill_history(dashboard: Dashboard, alarm_dev) -> None:
    """向仪表板历史队列填充 30 拍趋势：正常设备平稳，告警设备趋势抬升。"""
    N = 30
    for dev_id, series in dashboard.history.items():
        is_alarm = dev_id == alarm_dev
        for i in range(N):
            if is_alarm:
                # 温度 45 -> 78，振动 1.5 -> 5.2，逐步超限
                temp = round(45 + (78 - 45) * i / (N - 1), 2)
                vib = round(1.5 + (5.2 - 1.5) * i / (N - 1), 2)
            else:
                temp = round(45 + random.uniform(-3, 3), 2)
                vib = round(1.5 + random.uniform(-0.5, 0.5), 2)
            series["temperature"].append(temp)
            series["vibration"].append(vib)


def _build_state(alarm_dev):
    """构建设备/工单/读数/仪表板对象。返回 dashboard 与工单。"""
    equipments = build_initial_equipment()
    orders = default_work_orders()

    # 跑三类优化，保证工艺/优先级数据与主流程一致
    process_optimize.optimize_process(orders, equipments)
    priority_optimize.optimize_priority(orders)
    warehouse_optimize.optimize_warehouse(orders, equipments)
    for wo in orders:
        wo.progress = ORDER_PROGRESS.get(wo.order_id, 0.0)

    readings = {}
    for dev_id, eq in equipments.items():
        if alarm_dev and dev_id == alarm_dev:
            eq.blocked = True
            eq.available = False
            readings[dev_id] = {
                "temperature": 78.4, "vibration": 5.2, "status": "fault"
            }
        else:
            eq.blocked = False
            eq.available = True
            readings[dev_id] = {
                "temperature": round(random.uniform(42, 55), 2),
                "vibration": round(random.uniform(0.8, 2.2), 2),
                "status": config.HEALTHY_STATUS,
            }

    handler = _FakeHandler(readings)
    dashboard = Dashboard(equipments, handler, orders)
    _fill_history(dashboard, alarm_dev)
    return dashboard, orders


def _compose(dashboard: Dashboard, orders, title: str, out_path: str) -> None:
    """把布局图、趋势图、工单表合成一张整图保存。"""
    layout_img = _decode_b64_png(dashboard.render_layout())
    trend_img = _decode_b64_png(dashboard.render_trends())

    fig = plt.figure(figsize=(14, 9), facecolor="#1e1e1e")
    gs = fig.add_gridspec(2, 2, height_ratios=[3.2, 1.0],
                          hspace=0.18, wspace=0.08)

    ax_l = fig.add_subplot(gs[0, 0])
    ax_t = fig.add_subplot(gs[0, 1])
    ax_b = fig.add_subplot(gs[1, :])

    for ax, img in ((ax_l, layout_img), (ax_t, trend_img)):
        ax.imshow(img, aspect="auto")
        ax.axis("off")

    # 工单进度表
    ax_b.axis("off")
    ax_b.set_facecolor("#2b2b2b")
    cell_text = [[wo.order_id, wo.product_name, f"{int(wo.progress * 100)}%"]
                 for wo in orders]
    table = ax_b.table(
        cellText=cell_text,
        colLabels=["工单号", "产品", "加工进度"],
        cellLoc="center", loc="center",
        colWidths=[0.22, 0.3, 0.22],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 1.6)
    for (r, c), cell in table.get_celld().items():
        cell.set_facecolor("#2b2b2b" if r else "#3a3a3a")
        cell.set_text_props(color="#eee")
        if r == 0:
            cell.set_text_props(color="#fff", weight="bold")

    fig.suptitle(title, color="#eee", fontsize=16, weight="bold", y=0.97)
    fig.savefig(out_path, dpi=130, facecolor=fig.get_facecolor(),
                bbox_inches="tight")
    plt.close(fig)
    print(f"[capture] 已保存 -> {out_path}")


def main() -> None:
    out_dir = os.path.join(config.BASE_DIR, "docs", "screenshots")
    os.makedirs(out_dir, exist_ok=True)

    # 正常态
    dash_n, orders_n = _build_state(alarm_dev=None)
    _compose(dash_n, orders_n,
             "数字孪生车间 · 实时仪表板（正常运行）",
             os.path.join(out_dir, "dashboard_normal.png"))

    # 告警态：CNC-02 温度/振动超限并被禁用
    dash_a, orders_a = _build_state(alarm_dev="CNC-02")
    _compose(dash_a, orders_a,
             "数字孪生车间 · 实时仪表板（设备告警 · CNC-02 已禁用）",
             os.path.join(out_dir, "dashboard_alarm.png"))


if __name__ == "__main__":
    main()
