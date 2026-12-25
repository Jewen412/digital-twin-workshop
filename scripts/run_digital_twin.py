# -*- coding: utf-8 -*-
"""
run_digital_twin.py —— 系统集成入口（评分 G）
=====================================================================
一键启动全部组件：
  1. 工厂数据提取（dxf_extract）
  2. 初始三类 A* 优化并导出 CSV
  3. 启动 MQTT 模拟器 + 订阅处理器
  4. 启动监控线程：检测告警 -> 禁用设备 -> 触发重优化
  5. 启动实时仪表板
  6. Ctrl+C 优雅关闭：停模拟器/监控/仪表板，断开 MQTT 连接

运行：python scripts/run_digital_twin.py
"""

import time
import threading
import sys

import config
import csv_io
from models import build_initial_equipment, default_work_orders
import dxf_extract
import process_optimize
import priority_optimize
import warehouse_optimize
from mqtt_simulator import MqttSimulator
from mqtt_handler import MqttHandler
from monitor import Monitor
from replan import replan
from dashboard import Dashboard


def main() -> None:
    print("=" * 60)
    print(" 数字孪生车间数字孪生系统 启动中 ...")
    print("=" * 60)

    # 1) 工厂数据提取
    factory = dxf_extract.extract_factory_data()
    dxf_extract.save_factory_data(factory)
    print(f"[1/5] 工厂数据提取完成：{factory['meta']['device_count']} 台设备")

    equipments = build_initial_equipment()
    orders = default_work_orders()

    # 2) 初始三类优化
    proc = process_optimize.optimize_process(orders, equipments)
    csv_io.write_process_plan(process_optimize.export_csv(orders))
    pri = priority_optimize.optimize_priority(orders)
    csv_io.write_schedule(priority_optimize.export_csv(pri["ranked"]))
    wh = warehouse_optimize.optimize_warehouse(orders, equipments)
    csv_io.write_warehouse_sequence(warehouse_optimize.export_csv(wh["sequence"]))
    print("[2/5] 初始工艺路径 / 优先级 / 出入库优化完成，CSV 已导出")

    # 3) MQTT 模拟器 + 处理器
    handler = MqttHandler(equipments)
    simulator = MqttSimulator(equipments, on_message=handler.handle_message)
    simulator.start()
    print("[3/5] MQTT 仿真数据流已启动")

    # 4) 监控 + 重优化
    monitor = Monitor(equipments, handler)
    stop_event = threading.Event()

    def monitor_loop():
        while not stop_event.is_set():
            alarms = monitor.check_once()
            if alarms:
                print(f"[4/5] 检测到告警：{[a['device_id'] for a in alarms]}，触发重优化")
                replan(orders, equipments, reason=alarms[0]["alarm_type"])
            time.sleep(config.SIMULATION_TICK_SEC)

    monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
    monitor_thread.start()
    print("[4/5] 告警监控线程已启动")

    # 5) 仪表板
    dashboard = Dashboard(equipments, handler, orders)
    dashboard.start()
    print("[5/5] 仪表板已启动，等待实时数据刷新 ...")
    print("按 Ctrl+C 优雅关闭\n")

    # 主循环：保持主线程存活
    try:
        while not stop_event.is_set():
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[关闭] 正在优雅退出 ...")
    finally:
        stop_event.set()
        simulator.stop()
        handler.stop()
        dashboard.stop()
        print("[关闭] 全部组件已停止，MQTT 连接已断开。再见！")
        sys.exit(0)


if __name__ == "__main__":
    main()
