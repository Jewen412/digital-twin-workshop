# -*- coding: utf-8 -*-
"""
generate_layout_dxf.py —— 生成标准样例工厂布局 DXF（占位真实图纸）
=====================================================================
按项目场景生成工厂布局：4 台 CNC 加工中心 + 1 个质检站(CMM) +
1 个原料缓冲区 + 1 个成品输送带 + 1 个仓储区。

生成内容：
  - 按设备类型定义块（块名含 CNC / CMM / RAW / FIN / WH，便于 dxf_extract 识别）；
  - 每个工位一个 INSERT 块 + 占地矩形 + 文字标注；
  - 分图层绘制：CNC / CMM / RAW / FIN / WH；
  - 坐标与 config.INITIAL_STATIONS 保持一致，便于前后对照。

输出：config/factory_layout.dxf（dxf_extract.py 默认查找路径）。
后续拿到真实图纸时，直接替换该 DXF 即可，提取逻辑无需改动。
"""

import os
import ezdxf

import config


# 工位定义：id, 块名, 图层, 中心坐标, 占地宽/高, 传感器
STATIONS = [
    {"id": "CNC-01", "block": "CNC-01", "layer": "CNC", "x": 10.0, "y": 10.0, "w": 6.0, "h": 6.0,
     "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-02", "block": "CNC-02", "layer": "CNC", "x": 25.0, "y": 10.0, "w": 6.0, "h": 6.0,
     "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-03", "block": "CNC-03", "layer": "CNC", "x": 10.0, "y": 25.0, "w": 6.0, "h": 6.0,
     "sensors": ["temperature", "vibration", "status"]},
    {"id": "CNC-04", "block": "CNC-04", "layer": "CNC", "x": 25.0, "y": 25.0, "w": 6.0, "h": 6.0,
     "sensors": ["temperature", "vibration", "status"]},
    {"id": "CMM-01", "block": "CMM-01", "layer": "CMM", "x": 40.0, "y": 17.5, "w": 6.0, "h": 5.0,
     "sensors": ["temperature", "status"]},
    {"id": "RAW-01", "block": "RAW-01", "layer": "RAW", "x": 5.0, "y": 40.0, "w": 6.0, "h": 5.0,
     "sensors": ["status"]},
    {"id": "FIN-01", "block": "FIN-01", "layer": "FIN", "x": 40.0, "y": 40.0, "w": 6.0, "h": 5.0,
     "sensors": ["status"]},
    {"id": "WH-01", "block": "WH-01", "layer": "WH", "x": 55.0, "y": 17.5, "w": 6.0, "h": 8.0,
     "sensors": ["status"]},
]

LAYER_COLOR = {"CNC": 7, "CMM": 4, "RAW": 3, "FIN": 6, "WH": 8}


def _ensure_layers(doc) -> None:
    """创建所需图层（已存在则跳过）。"""
    for name, color in LAYER_COLOR.items():
        if name not in doc.layers:
            doc.layers.add(name, color=color)


def _define_block(doc, block_name: str, w: float, h: float) -> None:
    """在块内画一个占地矩形（中心为块原点）。"""
    if block_name in doc.blocks:
        return
    block = doc.blocks.new(name=block_name)
    hx, hy = w / 2, h / 2
    block.add_lwpolyline(
        [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)],
        close=True,
    )


def generate_dxf(out_path: str = None) -> str:
    out_path = out_path or os.path.join(config.CONFIG_DIR, "factory_layout.dxf")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    doc = ezdxf.new(dxfversion="R2010")
    _ensure_layers(doc)
    msp = doc.modelspace()

    for st in STATIONS:
        _define_block(doc, st["block"], st["w"], st["h"])
        # 插入块到工位中心
        msp.add_blockref(st["block"], (st["x"], st["y"]), dxfattribs={"layer": st["layer"]})
        # 占地矩形（与块内矩形重合，便于不显示块时也能看到轮廓）
        hx, hy = st["w"] / 2, st["h"] / 2
        msp.add_lwpolyline(
            [(st["x"] - hx, st["y"] - hy), (st["x"] + hx, st["y"] - hy),
             (st["x"] + hx, st["y"] + hy), (st["x"] - hx, st["y"] + hy),
             (st["x"] - hx, st["y"] - hy)],
            close=True, dxfattribs={"layer": st["layer"]},
        )
        # 文字标注：设备编号
        msp.add_text(
            st["id"], dxfattribs={"layer": st["layer"], "height": 1.2}
        ).set_placement((st["x"] - hx, st["y"] + hy + 0.6))

    doc.saveas(out_path)
    return out_path


def main() -> None:
    path = generate_dxf()
    print(f"[generate_layout_dxf] 样例工厂布局已生成 -> {path}")
    print(f"[generate_layout_dxf] 工位数量：{len(STATIONS)}")


if __name__ == "__main__":
    main()
