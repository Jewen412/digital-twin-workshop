# 数字孪生车间 Capstone3 工程骨架

面向《中国制造 2025》数字孪生车间：A* 优化工艺路径 / 加工优先级 / 出入库次序，
MQTT 仿真传感器数据流，实时仪表板，告警联动重优化。

## 一、目录结构

```
digital_twin_workshop/
├── config/                  # （可选）工厂布局 DXF 放这里
├── data/                    # 运行生成的 JSON / CSV 交付物
├── reports/                 # validation_report.txt
├── static/                  # Three.js / OrbitControls（fetch_static.py 下载，不随源码提交）
├── docs/
│   ├── screenshots/         # 仪表板截图（本地生成，见 1.2）
│   ├── 01_评分与交付物解读清单.md
│   └── 02_四人分工与制作计划.md
├── scripts/
│   ├── config.py            # 全局配置
│   ├── models.py            # 工单/工序/设备/传感器模型
│   ├── csv_io.py            # 统一 CSV 读写
│   ├── dxf_extract.py       # DXF 工厂数据提取 -> factory_data.json
│   ├── scheduler.py         # 可行性检查 + 贪心基线
│   ├── astar.py             # 通用 A* 搜索框架
│   ├── process_optimize.py  # 工艺路径优化 -> process_plan.csv
│   ├── priority_optimize.py # 加工优先级优化 -> schedule.csv
│   ├── warehouse_optimize.py# 出入库次序优化 -> warehouse_sequence.csv
│   ├── mqtt_simulator.py    # MQTT 数据模拟器（发布）
│   ├── mqtt_handler.py      # MQTT 订阅与分类（写 sensor_log.csv）
│   ├── monitor.py           # 告警检测与受影响设备识别
│   ├── replan.py            # 禁用设备 + 三类重优化 -> replan_log.csv
│   ├── fetch_static.py      # 下载 Three.js / OrbitControls 到 static/（首次运行）
│   ├── dashboard.py         # Flask + Three.js 3D 实时仪表板（状态变色 / 可旋转缩放）
│   ├── generate_layout_dxf.py# 生成标准样例工厂布局 DXF（占位真实图纸）
│   ├── capture_dashboard_screens.py# 生成仪表板正常/告警两态截图
│   ├── validation_report.py# 生成 validation_report.txt
│   └── run_digital_twin.py  # 集成入口（一键启动 + 优雅关闭）
├── requirements.txt
└── README.md
```

## 二、环境准备

```powershell
# 建议 Python 3.10+（当前 3.13 已验证）
pip install -r requirements.txt
```

## 三、运行方式

### 1. 只跑验证（生成 validation_report.txt 与三份优化 CSV）
```powershell
python scripts/validation_report.py
```

### 1.1 生成 / 替换工厂布局 DXF
```powershell
python scripts/generate_layout_dxf.py   # 生成 config/factory_layout.dxf（占位）
```
拿到真实图纸后，把 DXF 放入 `config/` 或 `data/`（命名 `factory_layout.dxf`）即可被 `dxf_extract.py` 自动读取。

### 1.2 生成仪表板截图
```powershell
python scripts/capture_dashboard_screens.py
# 输出 docs/screenshots/dashboard_normal.png（正常）
#          docs/screenshots/dashboard_alarm.png （告警 · CNC-02 已禁用）
# 3D 全景截图：docs/screenshots/dashboard_3d.png
```

### 2. 一键启动全流程（提取 + 优化 + MQTT + 监控 + 仪表板）
```powershell
python scripts/fetch_static.py   # 首次：下载 3D 所需 Three.js 到 static/（已存在则跳过）
python scripts/run_digital_twin.py
```
启动后浏览器访问：http://127.0.0.1:5000 （3D 车间模型 + 传感器趋势 + 工单进度）。
3D 视图中设备按工位坐标建模，健康绿色、告警红色；鼠标拖拽旋转、滚轮缩放、右键平移。

### 3. 离线 / 在线模式
- 离线（默认，`config.py` 中 `USE_LOCAL_MOCK=True`）：不依赖真实 MQTT broker，数据走内存，便于演示与评分。
- 在线：把 `USE_LOCAL_MOCK` 改为 `False`，并在 `config.py` 配置真实 broker 地址/端口。

## 四、交付物对照

| 文件 | 生成位置 | 由哪个脚本生成 |
|---|---|---|
| factory_data.json | data/ | dxf_extract.py |
| process_plan.csv | data/ | process_optimize.py |
| schedule.csv | data/ | priority_optimize.py |
| warehouse_sequence.csv | data/ | warehouse_optimize.py |
| sensor_log.csv | data/ | mqtt_handler.py |
| replan_log.csv | data/ | monitor.py / replan.py |
| validation_report.txt | reports/ | validation_report.py |
| dashboard_normal.png / dashboard_alarm.png / dashboard_3d.png | docs/screenshots/ | capture_dashboard_screens.py / 3D 视图 |
| digital_twin_demo.mp4 | 根目录 | 仪表板 30 秒录屏（待补） |
| Capstone3_Report.pdf | 根目录 | 结业报告（待补） |
| Peer_Review_Form.md | 根目录 | 同行评审（待补） |

## 五、待补工作（见 docs/02）

1. 四人分工已落实：黄伟翔、张亚鹏、裴锦龙、凌啸宇（详见 docs/02）；
2. 工厂布局 DXF 接入：已用 `generate_layout_dxf.py` 生成占位样例并跑通提取链路；拿到真实图纸后替换同名 DXF 即可；
3. 仪表板正常/告警截图与 3D 车间模型已生成；剩余 30 秒录屏；
4. 结业报告 PDF（章节 + 架构图 + 截图）；
5. 同行评审表。
