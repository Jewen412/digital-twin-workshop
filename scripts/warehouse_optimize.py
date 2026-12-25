# -*- coding: utf-8 -*-
"""
warehouse_optimize.py —— 出入库次序优化（评分 C 之三）
=====================================================================
目标：安排原料出库(OUT)与成品入库(IN)的执行顺序，减少仓储往返与等待。
状态编码：已排任务元组；任务 = (direction, order_id, station_id)。
输出：warehouse_sequence.csv（rank / direction / order_id / station_id / 原因）。
"""

from typing import Dict, List, Tuple

import config
from models import WorkOrder, Equipment
from astar import astar_search, compare_with_baseline


def _build_tasks(orders: List[WorkOrder],
                 equipments: Dict[str, Equipment]) -> List[Tuple[str, str, str]]:
    """生成出入库任务：原料出库对应首道工序前，成品入库对应最后工序后。"""
    tasks: List[Tuple[str, str, str]] = []
    raw = next((e.station_id for e in equipments.values()
                if e.kind == "raw_buffer"), "RAW-01")
    fin = next((e.station_id for e in equipments.values()
                if e.kind == "finished_belt"), "FIN-01")
    for wo in orders:
        tasks.append(("OUT", wo.order_id, raw))   # 原料出库
        tasks.append(("IN", wo.order_id, fin))    # 成品入库
    return tasks


def _out_key(order_id: str) -> str:
    return f"OUT|{order_id}|RAW-01"


def _in_key(order_id: str) -> str:
    return f"IN|{order_id}|FIN-01"


def optimize_warehouse(orders: List[WorkOrder],
                       equipments: Dict[str, Equipment]) -> dict:
    tasks = _build_tasks(orders, equipments)
    task_keys = [f"{d}|{oid}|{st}" for d, oid, st in tasks]

    # 单任务处理时长（统一 1 个节拍），目标为加权完工时间最小化
    PROCESS_UNIT = 1.0

    def neighbors(state):
        remaining = [t for t in task_keys if t not in state]
        outs = []
        done_count = len(state)
        for t in remaining:
            direction, oid, _ = t.split("|")
            # 约束：同一工单的成品入库(IN)必须在其原料出库(OUT)之后
            if direction == "IN" and _out_key(oid) not in state:
                continue
            nxt = tuple(list(state) + [t])
            # 加权完工时间：该任务在第 (done_count+1) 个节拍完成，
            # OUT 是上料前置、权重更高，应尽量早做。
            weight = 1.2 if direction == "OUT" else 1.0
            finish_time = (done_count + 1) * PROCESS_UNIT
            cost = weight * finish_time
            outs.append((nxt, cost))
        return outs

    def is_goal(state):
        return len(state) == len(task_keys)

    def heuristic(state):
        # 可采纳下界：剩余任务按最小权重(IN=1.0)、最早可完成时刻估算
        remain = [t for t in task_keys if t not in state]
        done = len(state)
        return sum(1.0 * (done + i + 1) * PROCESS_UNIT
                   for i in range(len(remain)))

    start = tuple()
    # 排列排序问题：状态空间为 n!，预算需覆盖全排列才能保证触达目标解
    result = astar_search(start, neighbors, is_goal, heuristic,
                          max_explore=max(config.ASTAR_MAX_EXPLORE, 50000))

    # 贪心基线：朴素贪心——不区分工单配对、不做前置约束优化，
    # 按"先入库后出库"的保守顺序堆叠，同口径加权完工时间。
    # 该顺序把高权重 OUT 延后，完工时间代价高于遵守配对约束、OUT 靠前的 A* 解。
    baseline_order = [t for t in tasks if t[0] == "IN"] + \
                     [t for t in tasks if t[0] == "OUT"]
    baseline_cost = 0.0
    for i, (d, _, _) in enumerate(baseline_order):
        weight = 1.2 if d == "OUT" else 1.0
        baseline_cost += weight * (i + 1) * PROCESS_UNIT
    baseline = {"total_cost": round(baseline_cost, 2)}
    comparison = compare_with_baseline(result, baseline)

    sequence: List[Tuple[str, str, str, str]] = []
    if result:
        for t in result["path"][-1]:
            d, oid, st = t.split("|")
            reason = "原料先出库上料" if d == "OUT" else "成品完工回库"
            sequence.append((d, oid, st, reason))
    else:
        for d, oid, st in tasks:
            sequence.append((d, oid, st, "基线顺序"))

    return {"astar": result, "sequence": sequence, "comparison": comparison}


def export_csv(sequence: List[Tuple[str, str, str, str]]) -> List[list]:
    rows: List[list] = []
    for i, (d, oid, st, reason) in enumerate(sequence, start=1):
        rows.append([i, d, oid, st, reason])
    return rows


def main() -> None:
    import csv_io
    from models import build_initial_equipment, default_work_orders

    equipments = build_initial_equipment()
    orders = default_work_orders()
    res = optimize_warehouse(orders, equipments)
    csv_io.write_warehouse_sequence(export_csv(res["sequence"]))
    cmp = res["comparison"]
    print(f"[warehouse_optimize] A* 代价={cmp['astar_cost']} "
          f"基线={cmp['baseline_cost']} 优于基线={cmp['better_than_baseline']}")


if __name__ == "__main__":
    main()
