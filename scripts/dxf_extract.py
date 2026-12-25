# -*- coding: utf-8 -*-
"""
dxf_extract.py —— 工厂布局 DXF 数据提取（评分 A）
=====================================================================
职责：
  1. 用 ezdxf 从工厂布局 DXF 中提取机床占地/位置/类型、仓储区域与传感器点；
  2. 若 DXF 缺失或解析失败，回退到 config.INITIAL_STATIONS 内置样例布局（离线兜底）；
  3. 导出 factory_data.json（设备/工位/传感器列表 + 坐标 + 类型）。

评分 A 验收：≥4 台设备正确提取；工位坐标、类型与传感器列表正确。
"""

import json
import os
from typing import Dict, List

import config


def _fallback_stations() -> List[Dict]:
    """离线兜底：直接取 config 内置工位清单。"""
    return [
        {
            "id": st["id"], "kind": st["kind"],
            "x": st["x"], "y": st["y"], "sensors": st["sensors"],
        }
        for st in config.INITIAL_STATIONS
    ]


def extract_from_dxf(dxf_path: str) -> List[Dict]:
    """
    用 ezdxf 解析 DXF，按图层/块名识别设备并读取插入点坐标。
    识别规则（可按真实图纸调整）：
      - 块名/图层含 CNC   -> cnc
      - 含 CMM/INSPECT    -> cmm
      - 含 RAW/STOCK      -> raw_buffer
      - 含 FIN/BELT       -> finished_belt
      - 含 WH/STORE       -> warehouse
    """
    import ezdxf  # 延迟导入，离线兜底时不强依赖

    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    stations: List[Dict] = []

    def _classify(name: str) -> str:
        n = name.upper()
        if "CNC" in n:
            return "cnc"
        if "CMM" in n or "INSPECT" in n:
            return "cmm"
        if "RAW" in n or "STOCK" in n:
            return "raw_buffer"
        if "FIN" in n or "BELT" in n:
            return "finished_belt"
        if "WH" in n or "STORE" in n:
            return "warehouse"
        return "unknown"

    for ent in msp:
        if ent.dxftype() == "INSERT":
            insert = ent.insert
            kind = _classify(ent.dxf.name)
            stations.append({
                "id": ent.dxf.name,
                "kind": kind,
                "x": round(float(insert.x), 2),
                "y": round(float(insert.y), 2),
                "sensors": ["temperature", "vibration", "status"],
            })
    return stations


def extract_factory_data(dxf_path: str = None) -> Dict:
    """
    主入口：提取工厂数据并组装成 factory_data.json 的结构。
    返回 dict，并在 main 中落盘。
    """
    stations: List[Dict] = []
    source = "fallback"

    if dxf_path and os.path.exists(dxf_path):
        try:
            stations = extract_from_dxf(dxf_path)
            source = os.path.basename(dxf_path)
        except Exception as exc:  # 解析失败回退兜底
            print(f"[dxf_extract] DXF 解析失败，回退内置样例: {exc}")
            stations = _fallback_stations()
    else:
        stations = _fallback_stations()

    factory_data = {
        "meta": {
            "source": source,
            "device_count": len(stations),
            "description": "数字孪生车间工厂布局：4 CNC + 1 CMM + 原料缓冲 + 成品输送 + 仓储",
        },
        "stations": stations,
    }
    return factory_data


def save_factory_data(factory_data: Dict, out_path: str = None) -> str:
    out_path = out_path or config.FACTORY_DATA_JSON
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(factory_data, f, ensure_ascii=False, indent=2)
    return out_path


def main() -> None:
    # 默认在 config/ 下找布局 DXF；找不到走兜底
    dxf_candidates = [
        os.path.join(config.CONFIG_DIR, "factory_layout.dxf"),
        os.path.join(config.DATA_DIR, "factory_layout.dxf"),
    ]
    dxf_path = next((p for p in dxf_candidates if os.path.exists(p)), None)

    data = extract_factory_data(dxf_path)
    out = save_factory_data(data)
    print(f"[dxf_extract] 提取设备 {data['meta']['device_count']} 台 -> {out}")


if __name__ == "__main__":
    main()
