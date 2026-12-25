# -*- coding: utf-8 -*-
"""
mqtt_simulator.py —— MQTT 传感器数据模拟器（评分 D：发布到正确主题）
=====================================================================
按节拍向各设备的 temperature / vibration / status 主题发布仿真数据。
USE_LOCAL_MOCK=True 时不连真实 broker，直接把读数推入内存回调（供 handler 消费）；
False 时使用 paho-mqtt 连接真实 broker。

主题约定：factory/<kind>/<dev_id>/<signal>
"""

import random
import time
import threading
from datetime import datetime
from typing import Dict, List, Optional

import config


class MqttSimulator:
    def __init__(self, equipments: Dict[str, object],
                 on_message=None):
        """
        :param equipments: 设备字典（models.Equipment）
        :param on_message: 本地模式回调 fn(device_id, signal, value, topic)
        """
        self.equipments = equipments
        self.on_message = on_message
        self._stop = threading.Event()
        self._client = None
        self._publisher = None

        if not config.USE_LOCAL_MOCK:
            self._connect_broker()

    def _connect_broker(self) -> None:
        import paho.mqtt.client as mqtt
        self._client = mqtt.Client()
        self._client.connect(config.MQTT_HOST, config.MQTT_PORT,
                             config.MQTT_KEEPALIVE)
        self._client.loop_start()

    # --- 数据生成 -------------------------------------------------------
    def _gen_reading(self, dev_id: str, signal: str) -> str:
        if signal == "temperature":
            # 多数时间处于健康区间 38~62℃，约 10% 概率出现高温尖峰（≥阈值）
            if random.random() < 0.10:
                return round(random.uniform(75.0, 80.0), 2)
            return round(random.uniform(38.0, 62.0), 2)
        if signal == "vibration":
            # 多数时间 0.6~3.0 mm/s，约 10% 概率出现振动尖峰（≥阈值）
            if random.random() < 0.10:
                return round(random.uniform(4.5, 5.0), 2)
            return round(random.uniform(0.6, 3.0), 2)
        # 状态：约 15% 概率故障(fault)，其余正常运行
        return config.FAULT_STATUS if random.random() < 0.15 else config.HEALTHY_STATUS

    def _topic(self, dev_id: str, signal: str) -> str:
        kind = self.equipments[dev_id].kind
        return config.TOPIC_TEMPLATE.format(dev_type=kind, dev_id=dev_id,
                                            signal=signal)

    def publish_once(self) -> List[dict]:
        """发布一轮全部设备读数，返回本轮记录（本地/真实统一接口）。"""
        records: List[dict] = []
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for dev_id, eq in self.equipments.items():
            for signal in eq.sensors:
                value = self._gen_reading(dev_id, signal)
                topic = self._topic(dev_id, signal)
                payload = {"timestamp": now, "value": value}

                if config.USE_LOCAL_MOCK:
                    if self.on_message:
                        self.on_message(dev_id, signal, value, topic)
                else:
                    self._client.publish(topic, str(payload))

                records.append({"timestamp": now, "device_id": dev_id,
                                "signal": signal, "value": value, "topic": topic})
        return records

    # --- 运行循环 -------------------------------------------------------
    def run(self) -> None:
        while not self._stop.is_set():
            self.publish_once()
            time.sleep(config.SIMULATION_TICK_SEC)

    def start(self) -> threading.Thread:
        t = threading.Thread(target=self.run, daemon=True)
        t.start()
        return t

    def stop(self) -> None:
        self._stop.set()
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()


def main() -> None:
    from models import build_initial_equipment
    equipments = build_initial_equipment()

    def _print(dev_id, signal, value, topic):
        print(f"[simulator] {topic} = {value}")

    sim = MqttSimulator(equipments, on_message=_print)
    print("[mqtt_simulator] 启动本地仿真（Ctrl+C 停止）")
    try:
        sim.run()
    except KeyboardInterrupt:
        sim.stop()
        print("\n[mqtt_simulator] 已停止")


if __name__ == "__main__":
    main()
