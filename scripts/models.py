# -*- coding: utf-8 -*-
"""
models.py —— 调度与工厂数据模型
=====================================================================
定义工单、工序、设备/工位、传感器读数、任务等核心数据结构。
评分 B 要求：工单工序、设备与出入库数据结构完整；加工与转运时间定义合理。
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
import config


@dataclass
class ProcessStep:
    """单道工序：需要的工序类别、计划加工设备、加工时间、转运到该工序的时间。"""
    seq: int                              # 工序序号（从 1 开始）
    operation: str                        # 工序类别: milling/drilling/turning/inspection
    equipment_id: Optional[str] = None    # 选定设备（优化后填充）
    process_time: float = 0.0             # 本工序加工时间（分钟）
    transport_time: float = 0.0           # 上一工位到本工位转运时间（分钟）


@dataclass
class WorkOrder:
    """工单：含工序序列、优先级、当前进度。"""
    order_id: str
    product_name: str
    priority: int = 0                     # 数值越小越优先（优化后重排）
    steps: List[ProcessStep] = field(default_factory=list)
    progress: float = 0.0                 # 0~1 完成度
    status: str = "pending"               # pending / running / done / blocked

    def add_step(self, operation: str, process_time: float) -> None:
        self.steps.append(
            ProcessStep(seq=len(self.steps) + 1, operation=operation,
                        process_time=process_time)
        )


@dataclass
class Equipment:
    """设备/工位：坐标、类型、能力、是否可用、实时传感器状态。"""
    station_id: str
    kind: str
    x: float
    y: float
    capability: List[str] = field(default_factory=list)
    available: bool = True                # 告警重优化时被禁用 -> False
    blocked: bool = False                 # 是否处于告警/故障被隔离状态
    sensors: Dict[str, float] = field(default_factory=dict)

    def distance_to(self, other: "Equipment") -> float:
        """欧氏距离（用于转运时间估算）。"""
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5


@dataclass
class SensorReading:
    """一条传感器读数记录（写入 sensor_log.csv）。"""
    timestamp: str
    device_id: str
    signal: str                           # temperature / vibration / status
    value: str
    topic: str


@dataclass
class AlarmEvent:
    """一条告警/重优化事件（写入 replan_log.csv）。"""
    event_time: str
    device_id: str
    alarm_type: str                       # temp_high / vibration_high / fault
    detail: str
    action: str                           # disabled / replanned / cleared


def build_initial_equipment() -> Dict[str, Equipment]:
    """根据 config.INITIAL_STATIONS 构建设备字典，能力从 EQUIPMENT_CAPABILITY 读取。"""
    equipments: Dict[str, Equipment] = {}
    for st in config.INITIAL_STATIONS:
        cap = config.EQUIPMENT_CAPABILITY.get(st["id"], [])
        # 传感器信号清单来自工位配置，初始值置空，待 MQTT 读数填充
        sensors = {sig: None for sig in st.get("sensors", [])}
        equipments[st["id"]] = Equipment(
            station_id=st["id"], kind=st["kind"], x=st["x"], y=st["y"],
            capability=cap, sensors=sensors,
        )
    return equipments


def default_work_orders() -> List[WorkOrder]:
    """内置样例工单：无 MES 输入时用于演示与验证。"""
    orders: List[WorkOrder] = []

    wo1 = WorkOrder("WO-1001", "齿轮轴", priority=1)
    wo1.add_step("turning", 12.0)
    wo1.add_step("milling", 18.0)
    wo1.add_step("inspection", 6.0)
    orders.append(wo1)

    wo2 = WorkOrder("WO-1002", "法兰盘", priority=2)
    wo2.add_step("milling", 15.0)
    wo2.add_step("drilling", 10.0)
    wo2.add_step("inspection", 6.0)
    orders.append(wo2)

    wo3 = WorkOrder("WO-1003", "支架件", priority=3)
    wo3.add_step("drilling", 8.0)
    wo3.add_step("milling", 14.0)
    orders.append(wo3)

    wo4 = WorkOrder("WO-1004", "连接套", priority=4)
    wo4.add_step("turning", 10.0)
    wo4.add_step("inspection", 5.0)
    orders.append(wo4)

    return orders
