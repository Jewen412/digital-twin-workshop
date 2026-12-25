# -*- coding: utf-8 -*-
"""
monitor.py —— 告警检测与受影响设备识别（评分 E 前半）
=====================================================================
职责：
  1. 依据阈值检测温度超限、振动超限、状态故障；
  2. 识别受影响设备并标记 blocked；
  3. 产生告警事件，交由 replan 触发重优化；
  4. 告警事件写入 replan_log.csv。
"""

from datetime import datetime
from typing import Dict, List, Optional

import config
import csv_io
from models import Equipment


class Monitor:
    def __init__(self, equipments: Dict[str, Equipment], handler):
        self.equipments = equipments
        self.handler = handler          # MqttHandler，读取 latest 实时读数
        self.active_alarms: Dict[str, List[str]] = {}  # device_id -> [alarm_type]

    def _now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def check_once(self) -> List[dict]:
        """检测一轮，返回本轮新产生的告警事件。"""
        latest = self.handler.get_latest()
        new_events: List[dict] = []

        for dev_id, readings in latest.items():
            eq = self.equipments.get(dev_id)
            if not eq:
                continue

            alarms: List[str] = []
            temp = readings.get("temperature")
            vib = readings.get("vibration")
            status = readings.get("status")

            if isinstance(temp, (int, float)) and temp >= config.TEMP_HIGH_THRESHOLD:
                alarms.append("temp_high")
            if isinstance(vib, (int, float)) and vib >= config.VIBRATION_HIGH_THRESHOLD:
                alarms.append("vibration_high")
            if status == config.FAULT_STATUS:
                alarms.append("fault")

            if alarms:
                eq.blocked = True
                eq.available = False       # 重优化时禁用该设备
                self.active_alarms[dev_id] = alarms
                for atype in alarms:
                    detail = self._detail(atype, readings)
                    event = {
                        "event_time": self._now(), "device_id": dev_id,
                        "alarm_type": atype, "detail": detail, "action": "disabled",
                    }
                    csv_io.append_replan_event(event)
                    new_events.append(event)
            else:
                # 恢复正常（若之前被隔离）
                if eq.blocked:
                    eq.blocked = False
                    eq.available = True
                    self.active_alarms.pop(dev_id, None)
                    csv_io.append_replan_event({
                        "event_time": self._now(), "device_id": dev_id,
                        "alarm_type": "recovered", "detail": "指标恢复正常",
                        "action": "cleared",
                    })

        return new_events

    @staticmethod
    def _detail(atype: str, readings: dict) -> str:
        if atype == "temp_high":
            return f"温度 {readings.get('temperature')}℃ ≥ {config.TEMP_HIGH_THRESHOLD}"
        if atype == "vibration_high":
            return f"振动 {readings.get('vibration')} ≥ {config.VIBRATION_HIGH_THRESHOLD}"
        return "设备状态故障(fault)"

    def blocked_devices(self) -> List[str]:
        return [d for d, eq in self.equipments.items() if eq.blocked]
