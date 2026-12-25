# -*- coding: utf-8 -*-
"""
csv_io.py —— 统一 CSV 读写
=====================================================================
集中定义 6 个交付 CSV 的表头与读写函数，其他脚本不得私改列名：
  - process_plan.csv       工艺路径
  - schedule.csv           加工优先级（工单顺序）
  - warehouse_sequence.csv 出入库次序
  - sensor_log.csv         传感器读数日志
  - replan_log.csv         告警重优化事件日志
  - validation 结果由 validation_report.py 生成 txt
"""

import csv
import os
import config

# 表头定义（列名固定，供评分核对）
HEADERS = {
    "process_plan": ["order_id", "seq", "operation", "equipment_id",
                     "process_time", "transport_time"],
    "schedule": ["rank", "order_id", "priority", "product_name", "est_finish_time"],
    "warehouse": ["rank", "direction", "order_id", "station_id", "sequence_reason"],
    "sensor_log": ["timestamp", "device_id", "signal", "value", "topic"],
    "replan_log": ["event_time", "device_id", "alarm_type", "detail", "action"],
}


def _write_csv(path: str, headers: list, rows: list) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def _read_csv(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, "r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# --- 工艺路径 ----------------------------------------------------------
def write_process_plan(rows: list) -> None:
    _write_csv(config.PROCESS_PLAN_CSV, HEADERS["process_plan"], rows)


def read_process_plan() -> list:
    return _read_csv(config.PROCESS_PLAN_CSV)


# --- 加工优先级 ---------------------------------------------------------
def write_schedule(rows: list) -> None:
    _write_csv(config.SCHEDULE_CSV, HEADERS["schedule"], rows)


def read_schedule() -> list:
    return _read_csv(config.SCHEDULE_CSV)


# --- 出入库次序 ---------------------------------------------------------
def write_warehouse_sequence(rows: list) -> None:
    _write_csv(config.WAREHOUSE_CSV, HEADERS["warehouse"], rows)


def read_warehouse_sequence() -> list:
    return _read_csv(config.WAREHOUSE_CSV)


# --- 传感器日志 ---------------------------------------------------------
def append_sensor_reading(reading: dict) -> None:
    """追加一条传感器记录（文件不存在则写表头）。"""
    need_header = not os.path.exists(config.SENSOR_LOG_CSV)
    os.makedirs(os.path.dirname(config.SENSOR_LOG_CSV), exist_ok=True)
    with open(config.SENSOR_LOG_CSV, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if need_header:
            writer.writerow(HEADERS["sensor_log"])
        writer.writerow([reading.get(h, "") for h in HEADERS["sensor_log"]])


def read_sensor_log() -> list:
    return _read_csv(config.SENSOR_LOG_CSV)


# --- 重优化日志 ---------------------------------------------------------
def append_replan_event(event: dict) -> None:
    need_header = not os.path.exists(config.REPLAN_LOG_CSV)
    os.makedirs(os.path.dirname(config.REPLAN_LOG_CSV), exist_ok=True)
    with open(config.REPLAN_LOG_CSV, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if need_header:
            writer.writerow(HEADERS["replan_log"])
        writer.writerow([event.get(h, "") for h in HEADERS["replan_log"]])


def read_replan_log() -> list:
    return _read_csv(config.REPLAN_LOG_CSV)
