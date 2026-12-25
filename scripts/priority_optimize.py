# -*- coding: utf-8 -*-
"""
priority_optimize.py —— 加工优先级优化（评分 C 之二）
=====================================================================
目标：决定工单加工先后次序，使整体完工时间（加权等待 + 加工）最小。
状态编码：已排工单的元组；动作为从未排集合中选下一个工单。
输出：schedule.csv（rank / order_id / priority / product_name / 预计完工）。
"""

from typing import Dict, List

import config
from models import WorkOrder
from astar import astar_search, compare_with_baseline


def _order_total_time(wo: WorkOrder) -> float:
    return round(sum(s.process_time + s.transport_time for s in wo.steps), 2)


def optimize_priority(orders: List[WorkOrder]) -> dict:
    order_ids = [wo.order_id for wo in orders]
    id_map = {wo.order_id: wo for wo in orders}

    def neighbors(state):
        remaining = [oid for oid in order_ids if oid not in state]
        outs = []
        for oid in remaining:
            nxt = tuple(list(state) + [oid])
            # 代价：被排在后面的工单等待时间（其加工时长 × 剩余在队数量近似）
            wait_cost = _order_total_time(id_map[oid]) * len(remaining)
            outs.append((nxt, wait_cost))
        return outs

    def is_goal(state):
        return len(state) == len(order_ids)

    def heuristic(state):
        remaining = [oid for oid in order_ids if oid not in state]
        return sum(_order_total_time(id_map[oid]) for oid in remaining)

    start = tuple()
    result = astar_search(start, neighbors, is_goal, heuristic,
                          max_explore=config.ASTAR_MAX_EXPLORE)

    # 贪心基线：按原始 priority 字段升序
    baseline_sorted = sorted(orders, key=lambda w: w.priority)
    baseline_cost = round(
        sum(_order_total_time(wo) * (len(orders) - i)
            for i, wo in enumerate(baseline_sorted)), 2)
    baseline = {"total_cost": baseline_cost}
    comparison = compare_with_baseline(result, baseline)

    ranked: List[WorkOrder] = []
    if result:
        ranked = [id_map[oid] for oid in result["path"][-1]]
        for i, wo in enumerate(ranked, start=1):
            wo.priority = i
    else:
        ranked = baseline_sorted

    return {"astar": result, "ranked": ranked, "comparison": comparison}


def export_csv(ranked: List[WorkOrder]) -> List[list]:
    rows: List[list] = []
    cum = 0.0
    for i, wo in enumerate(ranked, start=1):
        cum += _order_total_time(wo)
        rows.append([i, wo.order_id, wo.priority, wo.product_name,
                     round(cum, 2)])
    return rows


def main() -> None:
    import csv_io
    from models import default_work_orders

    orders = default_work_orders()
    res = optimize_priority(orders)
    csv_io.write_schedule(export_csv(res["ranked"]))
    cmp = res["comparison"]
    print(f"[priority_optimize] A* 代价={cmp['astar_cost']} "
          f"基线={cmp['baseline_cost']} 优于基线={cmp['better_than_baseline']}")


if __name__ == "__main__":
    main()
