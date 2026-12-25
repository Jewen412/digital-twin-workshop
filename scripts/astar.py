# -*- coding: utf-8 -*-
"""
astar.py —— 通用 A* 搜索框架（评分 C 算法底座）
=====================================================================
把 A* 的通用部分抽出来：开放表(优先队列)、关闭表、g/h 代价、路径回溯。
具体三类优化（工艺路径 / 优先级 / 出入库）通过传入：
  - start_state: 初始状态（可哈希，元组/字符串/整数）
  - neighbors_fn(state) -> List[(next_state, step_cost)]
  - is_goal(state) -> bool
  - heuristic(state) -> 启发式估计值 h
来复用同一套搜索逻辑。

设计说明：状态需可哈希；代价为非负数值。
"""

import heapq
from typing import Callable, List, Tuple, Optional


def astar_search(start_state,
                 neighbors_fn: Callable,
                 is_goal: Callable,
                 heuristic: Callable,
                 max_explore: int = 5000) -> Optional[dict]:
    """
    通用 A* 搜索。

    返回:
      None  -> 未在预算内找到可行解
      dict  -> {"path": [state...], "cost": 总代价, "explored": 扩展节点数}
    """
    # 开放表：(f=g+h, 计数, state, g)
    counter = 0
    open_heap: List[Tuple[float, int, object, float]] = []
    heapq.heappush(open_heap,
                   (heuristic(start_state), counter, start_state, 0.0))

    came_from: dict = {}                 # state -> 父状态
    g_score: dict = {start_state: 0.0}   # 到达各状态的已知最小代价
    closed = set()
    explored = 0

    while open_heap and explored < max_explore:
        f, _, current, g = heapq.heappop(open_heap)

        if current in closed:
            continue
        closed.add(current)
        explored += 1

        if is_goal(current):
            path = _reconstruct(came_from, current)
            return {"path": path, "cost": round(g, 2), "explored": explored}

        for nxt, step_cost in neighbors_fn(current):
            if nxt in closed:
                continue
            tentative_g = g + step_cost
            if tentative_g < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative_g
                came_from[nxt] = current
                counter += 1
                f_score = tentative_g + heuristic(nxt)
                heapq.heappush(open_heap,
                               (f_score, counter, nxt, tentative_g))

    return None  # 预算内无解


def _reconstruct(came_from: dict, current) -> list:
    """从终点回溯完整路径。"""
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def compare_with_baseline(astar_result: Optional[dict],
                          baseline: dict) -> dict:
    """
    对比 A* 与贪心基线，输出是否更优（评分 C：结果优于贪心基线）。
    """
    astar_cost = astar_result["cost"] if astar_result else float("inf")
    base_cost = baseline["total_cost"]
    return {
        "astar_cost": astar_cost,
        "baseline_cost": base_cost,
        "better_than_baseline": astar_cost < base_cost,
        "improvement": round(base_cost - astar_cost, 2)
        if astar_result else None,
    }
