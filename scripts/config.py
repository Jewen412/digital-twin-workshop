# -*- coding: utf-8 -*-
"""
config.py —— 全局配置集中管理
=====================================================================
集中放置：路径、MQTT 连接与主题、告警阈值、设备与工位清单、优化参数。
其他脚本一律从这里读配置，避免硬编码散落各处。

离线兜底：USE_LOCAL_MOCK=True 时，不依赖真实 MQTT broker 与 AutoCAD，
全部走本地内存模拟，保证骨架在无外部环境下也能跑通演示。
"""

import os

# ----------------------------------------------------------------------
# 路径配置（基于本文件所在位置推导，兼容打包/直接运行两种方式）
# ----------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

for _d in (DATA_DIR, CONFIG_DIR, REPORT_DIR):
    os.makedirs(_d, exist_ok=True)

# 交付物文件路径
FACTORY_DATA_JSON = os.path.join(DATA_DIR, "factory_data.json")
PROCESS_PLAN_CSV = os.path.join(DATA_DIR, "process_plan.csv")
SCHEDULE_CSV = os.path.join(DATA_DIR, "schedule.csv")
WAREHOUSE_CSV = os.path.join(DATA_DIR, "warehouse_sequence.csv")
SENSOR_LOG_CSV = os.path.join(DATA_DIR, "sensor_log.csv")
REPLAN_LOG_CSV = os.path.join(DATA_DIR, "replan_log.csv")
VALIDATION_TXT = os.path.join(REPORT_DIR, "validation_report.txt")

# ----------------------------------------------------------------------
# 运行模式
# ----------------------------------------------------------------------
USE_LOCAL_MOCK = True          # True=本地内存模拟；False=连接真实 MQTT broker
SIMULATION_TICK_SEC = 1.0      # 仿真节拍（秒）
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_PORT = 5000

# ----------------------------------------------------------------------
# MQTT 配置（评分 D：模拟器发布到正确主题，处理器接收并分类）
# 主题约定：factory/<设备类型>/<设备id>/<信号类型>
# ----------------------------------------------------------------------
MQTT_HOST = "127.0.0.1"
MQTT_PORT = 1883
MQTT_KEEPALIVE = 60

TOPIC_TEMPLATE = "factory/{dev_type}/{dev_id}/{signal}"
SIGNAL_TEMPERATURE = "temperature"
SIGNAL_VIBRATION = "vibration"
SIGNAL_STATUS = "status"

# ----------------------------------------------------------------------
# 告警阈值（评分 E：检测告警并识别受影响设备）
# ----------------------------------------------------------------------
TEMP_HIGH_THRESHOLD = 75.0     # 温度超限阈值（℃）
VIBRATION_HIGH_THRESHOLD = 4.5 # 振动超限阈值（mm/s）
FAULT_STATUS = "fault"          # 故障状态标记
HEALTHY_STATUS = "running"

# ----------------------------------------------------------------------
# 初始设备 / 工位清单（4 CNC + 1 CMM + 1 原料缓冲 + 1 成品输送）
# 坐标为工厂布局中的示意坐标，真实值由 dxf_extract.py 从 DXF 覆盖。
# kind: cnc / cmm / raw_buffer / finished_belt / warehouse
# ----------------------------------------------------------------------
INITIAL_STATIONS = [
    {"id": "CNC-01", "kind": "cnc",            "x": 10.0, "y": 10.0, "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-02", "kind": "cnc",            "x": 25.0, "y": 10.0, "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-03", "kind": "cnc",            "x": 10.0, "y": 25.0, "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-04", "kind": "cnc",            "x": 25.0, "y": 25.0, "sensors": ["temperature", "vibration", "status"]},
    {"id": "CMM-01", "kind": "cmm",            "x": 40.0, "y": 17.5, "sensors": ["temperature", "status"]},
    {"id": "RAW-01", "kind": "raw_buffer",     "x": 5.0,  "y": 40.0, "sensors": ["status"]},
    {"id": "FIN-01", "kind": "finished_belt",  "x": 40.0, "y": 40.0, "sensors": ["status"]},
    {"id": "WH-01",  "kind": "warehouse",      "x": 55.0, "y": 17.5, "sensors": ["status"]},
]

# 设备加工能力（可加工的工序类别）
EQUIPMENT_CAPABILITY = {
    "CNC-01": ["milling", "drilling"],
    "CNC-02": ["milling", "drilling"],
    "CNC-03": ["turning", "drilling"],
    "CNC-04": ["turning", "milling"],
    "CMM-01": ["inspection"],
}

# ----------------------------------------------------------------------
# 优化参数（评分 C：A* 搜索）
# ----------------------------------------------------------------------
ASTAR_MAX_EXPLORE = 5000       # 单次搜索最大扩展节点数，防止状态空间爆炸
TRANSPORT_TIME_PER_UNIT = 0.5  # 工位间每单位距离转运时间（分钟）
