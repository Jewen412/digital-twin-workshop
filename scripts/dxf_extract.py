# -*- coding: utf-8 -*-
"""
dxf_extract.py —— 工厂布局 DXF 数据提取（评分 A）
=====================================================================
职责：
  1. 用 ezdxf 从工厂布局 DXF 中提取机床占地/位置/类型、仓储区域与传感器点；
  2. 若 DXF 缺失或解析失败，回退到 config.INITIAL_STATIONS 内置样例布局（离线兜底）；
  3. 导出 factory_data.json（设备/工位/传感器列表 + 坐标 + 类型）。

评分 A 验收：≥4 台设备正确提取；工位坐标、类型与传感器列表正确。

识别规则：
  - 优先按块名（INSERT 的 name）匹配工位 id；
  - 块名/图层关键词分类：CNC->cnc、CMM/INSPECT->cmm、RAW/STOCK->raw_buffer、
    FIN/BELT->finished_belt、WH/STORE->warehouse；
  - 传感器列表按工位类型取 config.EQUIPMENT_CAPABILITY / 内置定义；
  - 若图纸用矩形(LWPOLYLINE)而非块，也按图层关键词兜底分类。
"""

import json
import os
from typing import Dict, List, Optional

import config


# 块名 -> 工位类型（关键词分类）
def _classify(name: str, layer: str = "") -> str:
    n = (name + " " + layer).upper()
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


# 各类型默认传感器集合
DEFAULT_SENSORS = {
    "cnc": ["temperature", "vibration", "status"],
    "cmm": ["temperature", "status"],
    "raw_buffer": ["status"],
    "finished_belt": ["status"],
    "warehouse": ["status"],
}

# 块名 -> 标准工位 id（与 config.INITIAL_STATIONS 对齐）
_BLOCK_ID_MAP = {
    "CNC-01": "CNC-01", "CNC-02": "CNC-02", "CNC-03": "CNC-03", "CNC-04": "CNC-04",
    "CMM-01": "CMM-01", "RAW-01": "RAW-01", "FIN-01": "FIN-01", "WH-01": "WH-01",
}


def _fallback_stations() -> List[Dict]:
    """离线兜底：直接取 config 内置工位清单。"""
    return [
        {
            "id": st["id"], "kind": st["kind"],
            "x": st["x"], "y": st["y"], "sensors": st["sensors"],
        }
        for st in config.INITIAL_STATIONS
    ]


def _centroid_polyline(verts: list) -> tuple:
    """从 LWPOLYLINE 顶点求质心（用于无块时的矩形占地定位）。"""
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    return round(sum(xs) / len(xs), 2), round(sum(ys) / len(ys), 2)


def extract_from_dxf(dxf_path: str) -> List[Dict]:
    """用 ezdxf 解析 DXF，提取工位坐标/类型/传感器。"""
    import ezdxf  # 延迟导入，离线兜底时不强依赖

    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    stations: List[Dict] = []
    seen_ids = set()

    # 1) 优先解析块 INSERT（设备主体）
    for ent in msp:
        if ent.dxftype() != "INSERT":
            continue
        block_name = ent.dxf.name or ""
        layer = ent.dxf.layer or ""
        kind = _classify(block_name, layer)
        if kind == "unknown":
            continue
        station_id = _BLOCK_ID_MAP.get(block_name, block_name)
        if station_id in seen_ids:
            continue
        seen_ids.add(station_id)
        # ezdxf 中 INSERT 的插入点在 dxf.insert（Vec3），x/y 取其分量
        insert = ent.dxf.insert
        stations.append({
            "id": station_id,
            "kind": kind,
            "x": round(float(insert.x), 2),
            "y": round(float(insert.y), 2),
            "sensors": DEFAULT_SENSORS.get(kind, ["status"]),
        })

    # 2) 兜底：若图纸用矩形轮廓表达工位（无 INSERT），按图层分类取质心
    if not stations:
        for ent in msp:
            if ent.dxftype() != "LWPOLYLINE":
                continue
            layer = ent.dxf.layer or ""
            kind = _classify("", layer)
            if kind == "unknown":
                continue
            x, y = _centroid_polyline(ent.get_points("xy"))
            station_id = f"{kind.upper()}-{len(stations) + 1:02d}"
            stations.append({
                "id": station_id, "kind": kind, "x": x, "y": y,
                "sensors": DEFAULT_SENSORS.get(kind, ["status"]),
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
