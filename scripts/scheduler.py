# -*- coding: utf-8 -*-
"""
scheduler.py —— 调度状态空间与可行性检查 + 贪心基线（评分 B / C 对比基线）
=====================================================================
职责：
  1. 构建设备-工序可行性映射：某工序能否在某台可用设备上加工；
  2. 可行性检查：设备是否可用、能力是否匹配；
  3. 贪心基线：按就近/最快可得设备做一个朴素排程，作为 A* 的对比基准。
"""

from typing import Dict, List, Optional, Tuple

import config
from models import WorkOrder, Equipment, ProcessStep


def is_feasible(step: ProcessStep, equip: Equipment) -> Tuple[bool, str]:
    """检查某道工序能否在指定设备上加工。返回(是否可行, 原因)。"""
    if not equip.available:
        return False, f"{equip.station_id} 已被禁用/隔离"
    if equip.blocked:
        return False, f"{equip.station_id} 处于告警状态"
    if step.operation not in equip.capability:
        return False, f"{equip.station_id} 不具备 {step.operation} 能力"
    return True, "ok"


def feasible_equipment(step: ProcessStep,
                      equipments: Dict[str, Equipment]) -> List[Equipment]:
    """返回可加工该工序的所有可用设备。"""
    return [eq for eq in equipments.values() if is_feasible(step, eq)[0]]


def estimate_transport(prev_equip: Optional[Equipment],
                      next_equip: Equipment) -> float:
    """估算转运时间：距离 × 单位距离转运时间。"""
    if prev_equip is None:
        return 0.0
    return round(prev_equip.distance_to(next_equip) *
                 config.TRANSPORT_TIME_PER_UNIT, 2)


def greedy_baseline(orders: List[WorkOrder],
                    equipments: Dict[str, Equipment]) -> Dict[str, object]:
    """
    贪心基线：每道工序选当前可行、加工时间最短（同分则距离最近）的设备。
    返回基线统计信息（总加工/转运时间、各工序设备分配），供 A* 对比。
    """
    total_process = 0.0
    total_transport = 0.0
    plan: List[Dict] = []

    for wo in orders:
        prev: Optional[Equipment] = None
        for step in wo.steps:
            candidates = feasible_equipment(step, equipments)
            if not candidates:
                plan.append({"order_id": wo.order_id, "seq": step.seq,
                             "equipment": None, "note": "无可供设备"})
                continue
            # 贪心：加工时间短优先，其次距离近
            candidates.sort(key=lambda e: (step.process_time,
                                           prev.distance_to(e) if prev else 0))
            chosen = candidates[0]
            transport = estimate_transport(prev, chosen)
            step.equipment_id = chosen.station_id
            step.transport_time = transport
            total_process += step.process_time
            total_transport += transport
            plan.append({"order_id": wo.order_id, "seq": step.seq,
                         "equipment": chosen.station_id,
                         "process_time": step.process_time,
                         "transport": transport})
            prev = chosen

    return {
        "method": "greedy",
        "total_process_time": round(total_process, 2),
        "total_transport_time": round(total_transport, 2),
        "total_cost": round(total_process + total_transport, 2),
        "plan": plan,
    }


def check_feasibility_all(orders: List[WorkOrder],
                          equipments: Dict[str, Equipment]) -> List[str]:
    """全量可行性检查，返回告警/不可行条目列表（空=全部可行）。"""
    issues: List[str] = []
    for wo in orders:
        for step in wo.steps:
            if not feasible_equipment(step, equipments):
                issues.append(
                    f"[{wo.order_id}] 工序{step.seq} {step.operation} 无可供设备")
    return issues
