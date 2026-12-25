# -*- coding: utf-8 -*-
"""
process_optimize.py —— 工艺路径优化（评分 C 之一）
=====================================================================
目标：在工厂状态图上用 A* 搜索，为每个工单的工序序列选择加工设备，
使总加工 + 转运代价最小。

状态：(工单索引, 工序索引, 上一台设备id) —— 即各工单已完成的工序进度；
边权：当前工序加工时间 + 工位间转运时间；
启发函数 h：剩余工序最短加工时间之和（下界只计加工时间、不计转运，可采纳）；
告警重优化：被禁用/隔离的设备节点不进入可行设备集合，重新搜索；
输出：process_plan.csv（工序序列 + 设备 + 加工/转运时间）。
"""

from typing import Dict, List, Optional

import config
from models import WorkOrder, Equipment
from scheduler import feasible_equipment, estimate_transport
from astar import astar_search, compare_with_baseline


def _state_key(order_idx: int, step_idx: int, prev_eq: Optional[str]) -> tuple:
    return (order_idx, step_idx, prev_eq)


def optimize_process(orders: List[WorkOrder],
                     equipments: Dict[str, Equipment]) -> dict:
    """对全部工单做工序-设备选择优化。返回 A* 结果与基线对比。"""

    # ---- 以第一工单第一道工序为起点的简化状态空间（骨架：逐工序扩展）----
    baseline_plan = None

    def neighbors(state):
        order_idx, step_idx, prev_eq = state
        if order_idx >= len(orders):
            return []
        wo = orders[order_idx]
        if step_idx >= len(wo.steps):
            # 下一工单
            nxt = _state_key(order_idx + 1, 0, None)
            return [(nxt, 0.0)]
        step = wo.steps[step_idx]
        prev = equipments.get(prev_eq) if prev_eq else None
        outs = []
        for eq in feasible_equipment(step, equipments):
            transport = estimate_transport(prev, eq)
            cost = step.process_time + transport
            nxt = _state_key(order_idx, step_idx + 1, eq.station_id)
            outs.append((nxt, cost))
        return outs

    def is_goal(state):
        order_idx, step_idx, _ = state
        return order_idx >= len(orders)

    def heuristic(state):
        # 启发 h：剩余工序最短加工时间之和（下界，不计转运，保证可采纳）。
        # 对当前工单从 step_idx 起，其余工单从第 0 道工序起，累加各自加工时间。
        order_idx, step_idx, _ = state
        remain_process = 0.0
        for k in range(order_idx, len(orders)):
            start = step_idx if k == order_idx else 0
            for step in orders[k].steps[start:]:
                remain_process += step.process_time
        return remain_process

    start = _state_key(0, 0, None)
    result = astar_search(start, neighbors, is_goal, heuristic,
                          max_explore=config.ASTAR_MAX_EXPLORE)

    # 贪心基线（供对比）
    from scheduler import greedy_baseline
    baseline = greedy_baseline(orders, equipments)
    comparison = compare_with_baseline(result, baseline)

    # 把 A* 路径上的设备分配回写到工单（路径中每步携带设备选择）
    if result:
        _apply_plan_from_path(result["path"], orders, equipments)

    return {"astar": result, "baseline": baseline, "comparison": comparison}


def _apply_plan_from_path(path: list, orders: List[WorkOrder],
                         equipments: Dict[str, Equipment]) -> None:
    """根据搜索路径回填每道工序的设备与转运时间。"""
    for state in path:
        order_idx, step_idx, prev_eq = state
        if order_idx >= len(orders):
            continue
        wo = orders[order_idx]
        if step_idx == 0:
            continue
        step = wo.steps[step_idx - 1]
        if prev_eq:
            step.equipment_id = prev_eq
            prev_equip = equipments.get(
                orders[order_idx].steps[step_idx - 2].equipment_id) \
                if step_idx > 1 else None
            step.transport_time = estimate_transport(prev_equip,
                                                    equipments[prev_eq])


def export_csv(orders: List[WorkOrder]) -> List[list]:
    """组装 process_plan.csv 行。"""
    rows: List[list] = []
    for wo in orders:
        for step in wo.steps:
            rows.append([wo.order_id, step.seq, step.operation,
                         step.equipment_id or "", step.process_time,
                         step.transport_time])
    return rows


def main() -> None:
    import csv_io
    from models import build_initial_equipment, default_work_orders

    equipments = build_initial_equipment()
    orders = default_work_orders()
    res = optimize_process(orders, equipments)
    csv_io.write_process_plan(export_csv(orders))
    cmp = res["comparison"]
    print(f"[process_optimize] A* 代价={cmp['astar_cost']} "
          f"基线={cmp['baseline_cost']} 优于基线={cmp['better_than_baseline']}")


if __name__ == "__main__":
    main()
