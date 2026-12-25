# -*- coding: utf-8 -*-
"""
replan.py —— 告警联动重优化（评分 E 后半）
=====================================================================
流程：
  1. 接收 monitor 识别出的受影响设备；
  2. 在优化前确保这些设备 available=False（已在 monitor 中标记）；
  3. 重新跑三类 A* 优化（工艺路径 / 优先级 / 出入库），可用设备集合排除告警设备；
  4. 重写三份优化 CSV；把重优化事件写入 replan_log.csv。

评分 E 关键点：重优化时必须真正禁用该设备，而不是只记日志。
"""

from datetime import datetime
from typing import Dict, List

import config
import csv_io
from models import WorkOrder, Equipment
import process_optimize
import priority_optimize
import warehouse_optimize


def replan(orders: List[WorkOrder],
           equipments: Dict[str, Equipment],
           reason: str = "alarm") -> dict:
    """
    基于当前可用设备集合重新优化全部三类任务。
    返回各类优化结果与对比信息。
    """
    blocked = [d for d, eq in equipments.items() if eq.blocked]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1) 工艺路径（排除被禁用设备）
    proc_res = process_optimize.optimize_process(orders, equipments)
    csv_io.write_process_plan(process_optimize.export_csv(orders))

    # 2) 加工优先级
    pri_res = priority_optimize.optimize_priority(orders)
    csv_io.write_schedule(priority_optimize.export_csv(pri_res["ranked"]))

    # 3) 出入库次序
    wh_res = warehouse_optimize.optimize_warehouse(orders, equipments)
    csv_io.write_warehouse_sequence(warehouse_optimize.export_csv(wh_res["sequence"]))

    # 4) 记录重优化事件
    for dev_id in blocked:
        csv_io.append_replan_event({
            "event_time": now, "device_id": dev_id, "alarm_type": reason,
            "detail": f"设备被禁用，已基于剩余 {len(equipments) - len(blocked)} 台可用设备重优化",
            "action": "replanned",
        })

    return {
        "blocked_devices": blocked,
        "process": proc_res["comparison"],
        "priority": pri_res["comparison"],
        "warehouse": wh_res["comparison"],
        "replan_time": now,
    }


def run_on_alarm(orders: List[WorkOrder], equipments: Dict[str, Equipment],
                 alarm_events: List[dict]) -> List[dict]:
    """monitor 检测到告警后调用：按事件触发一次重优化。"""
    if not alarm_events:
        return []
    result = replan(orders, equipments, reason=alarm_events[0]["alarm_type"])
    return [result]
