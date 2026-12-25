# -*- coding: utf-8 -*-
"""
mqtt_handler.py —— MQTT 订阅与消息分类（评分 D：接收并分类，日志填充）
=====================================================================
职责：
  1. 订阅约定主题；本地模式下由 simulator 直接回调 handle_message；
  2. 按信号类型分类（temperature / vibration / status）；
  3. 更新设备实时传感器状态，并追加写入 sensor_log.csv；
  4. 暴露实时状态给 monitor 与 dashboard。
"""

import threading
from datetime import datetime
from typing import Dict, List, Optional

import config
import csv_io
from models import Equipment


class MqttHandler:
    def __init__(self, equipments: Dict[str, Equipment]):
        self.equipments = equipments
        self._lock = threading.Lock()
        self._client = None
        # 实时最新读数：{device_id: {signal: value}}
        self.latest: Dict[str, Dict[str, object]] = {
            dev_id: {} for dev_id in equipments
        }

        if not config.USE_LOCAL_MOCK:
            self._connect_and_subscribe()

    def _connect_and_subscribe(self) -> None:
        import paho.mqtt.client as mqtt
        self._client = mqtt.Client()
        self._client.on_message = self._on_message_cb
        self._client.connect(config.MQTT_HOST, config.MQTT_PORT,
                             config.MQTT_KEEPALIVE)
        for dev_id, eq in self.equipments.items():
            for signal in eq.sensors:
                topic = config.TOPIC_TEMPLATE.format(
                    dev_type=eq.kind, dev_id=dev_id, signal=signal)
                self._client.subscribe(topic)
        self._client.loop_start()

    # --- 统一消息入口（本地回调 / 真实 broker 回调都走这里）-------------
    def handle_message(self, device_id: str, signal: str, value,
                       topic: str) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            self.latest.setdefault(device_id, {})[signal] = value
            # 同步到设备对象
            if device_id in self.equipments:
                self.equipments[device_id].sensors[signal] = value

        # 写日志（分类信号已在 signal 字段体现）
        csv_io.append_sensor_reading({
            "timestamp": now, "device_id": device_id, "signal": signal,
            "value": value, "topic": topic,
        })

    def _on_message_cb(self, client, userdata, msg):
        # 解析 topic：factory/<kind>/<dev_id>/<signal>
        parts = msg.topic.split("/")
        if len(parts) >= 4:
            dev_id, signal = parts[2], parts[3]
            self.handle_message(dev_id, signal, msg.payload.decode(), msg.topic)

    # --- 给监控/仪表板读取 ----------------------------------------------
    def get_latest(self) -> Dict[str, Dict[str, object]]:
        with self._lock:
            return {k: dict(v) for k, v in self.latest.items()}

    def get_device_status(self, device_id: str) -> Dict[str, object]:
        return self.latest.get(device_id, {})

    def stop(self) -> None:
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()
