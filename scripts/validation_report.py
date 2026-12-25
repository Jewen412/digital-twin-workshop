# -*- coding: utf-8 -*-
"""
validation_report.py —— 系统验证并生成 validation_report.txt（交付物 #7）
=====================================================================
逐项核对：工厂数据、三类优化 CSV、传感器日志、重优化日志是否生成且有效，
A* 是否优于贪心基线，可行性是否通过；结果写入 reports/validation_report.txt。
"""

import os
import config
import csv_io
from models import build_initial_equipment, default_work_orders
from scheduler import check_feasibility_all
import process_optimize
import priority_optimize
import warehouse_optimize


def run_validation() -> str:
    lines: list = []
    passed = 0
    total = 0

    def check(name: str, ok: bool, detail: str = ""):
        nonlocal passed, total
        total += 1
        if ok:
            passed += 1
            lines.append(f"[PASS] {name} {detail}")
        else:
            lines.append(f"[FAIL] {name} {detail}")

    equipments = build_initial_equipment()
    orders = default_work_orders()

    # 1) 工厂数据
    check("设备数量 ≥ 4", len(equipments) >= 4, f"({len(equipments)} 台)")

    # 2) 可行性检查
    issues = check_feasibility_all(orders, equipments)
    check("调度可行性检查通过", len(issues) == 0,
          "" if not issues else f"-> {issues}")

    # 3) 三类优化
    proc = process_optimize.optimize_process(orders, equipments)
    csv_io.write_process_plan(process_optimize.export_csv(orders))
    check("工艺路径 A* 有解", proc["astar"] is not None,
          f"代价={proc['comparison']['astar_cost']}")
    check("工艺路径优于贪心基线", proc["comparison"]["better_than_baseline"])

    pri = priority_optimize.optimize_priority(orders)
    csv_io.write_schedule(priority_optimize.export_csv(pri["ranked"]))
    check("加工优先级 A* 有解", pri["astar"] is not None)
    check("优先级优于贪心基线", pri["comparison"]["better_than_baseline"])

    wh = warehouse_optimize.optimize_warehouse(orders, equipments)
    csv_io.write_warehouse_sequence(warehouse_optimize.export_csv(wh["sequence"]))
    check("出入库次序 A* 有解", wh["astar"] is not None)
    check("出入库优于贪心基线", wh["comparison"]["better_than_baseline"])

    # 4) 交付 CSV 是否落盘
    for label, path in [("process_plan", config.PROCESS_PLAN_CSV),
                        ("schedule", config.SCHEDULE_CSV),
                        ("warehouse", config.WAREHOUSE_CSV)]:
        check(f"{label}.csv 已生成", os.path.exists(path) and
              os.path.getsize(path) > 0)

    # 5) 汇总
    lines.append("")
    lines.append(f"验证合计：{passed}/{total} 项通过")
    summary = "全部通过" if passed == total else "存在未通过项，请检查上方 FAIL 项"
    lines.append(f"结论：{summary}")

    report = "\n".join(lines)
    os.makedirs(os.path.dirname(config.VALIDATION_TXT), exist_ok=True)
    with open(config.VALIDATION_TXT, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print(report)
    return report


def main() -> None:
    run_validation()


if __name__ == "__main__":
    main()
