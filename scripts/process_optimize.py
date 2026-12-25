# -*- coding: utf-8 -*-
"""
process_optimize.py —— 工艺路径优化（评分 C 之一）
=====================================================================
目标：为每个工单的工序序列选择加工设备，使总加工 + 转运代价最小。
状态编码：(工单索引, 工序索引, 上一台设备id)；动作为当前工序选择可行设备。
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
        # 剩余工序粗估：剩余工序数 × 平均加工时间（可采纳下界）
        order_idx, step_idx, _ = state
        remain = 0
        for k in range(order_idx, len(orders)):
            start = step_idx if k == order_idx else 0
            remain += max(0, len(orders[k].steps) - start)
        return remain * 5.0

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
