# -*- coding: utf-8 -*-
"""
dashboard.py —— 实时数字孪生仪表板（评分 F）
=====================================================================
布局：
  - 左侧：工厂工位布局（设备点位 + 状态颜色，告警标红）；
  - 右侧：传感器趋势子图（温度/振动折线）+ 工单进度；
  - 实时刷新：从 MqttHandler 读取最新读数。

实现方式：Flask 提供 Web 页面，matplotlib 渲染布局图与趋势图为图片，
前端按节拍轮询刷新。离线 mock 模式下同样可跑。
"""

import threading
from collections import deque
from typing import Dict, Deque

import config


class Dashboard:
    def __init__(self, equipments, handler, orders):
        self.equipments = equipments
        self.handler = handler
        self.orders = orders
        # 历史趋势：{device_id: {signal: deque}}
        self.history: Dict[str, Dict[str, Deque]] = {
            dev_id: {"temperature": deque(maxlen=30),
                     "vibration": deque(maxlen=30)}
            for dev_id in equipments
        }
        self._app = None
        self._server_thread = None

    # --- 数据维护 -------------------------------------------------------
    def update_history(self) -> None:
        latest = self.handler.get_latest()
        for dev_id, readings in latest.items():
            for signal in ("temperature", "vibration"):
                val = readings.get(signal)
                if isinstance(val, (int, float)):
                    self.history[dev_id][signal].append(val)

    # --- 布局图（matplotlib -> base64）---------------------------------
    def render_layout(self) -> str:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import base64, io

        fig, ax = plt.subplots(figsize=(7, 5))
        for dev_id, eq in self.equipments.items():
            color = "#d9534f" if eq.blocked else "#5cb85c"
            ax.scatter(eq.x, eq.y, s=260, c=color, edgecolors="black", zorder=3)
            ax.annotate(dev_id, (eq.x, eq.y), textcoords="offset points",
                        xytext=(8, 4), fontsize=8)
        ax.set_title("Workshop Layout (Digital Twin)")
        ax.set_xlim(0, 60)
        ax.set_ylim(0, 45)
        ax.grid(True, linestyle="--", alpha=0.4)

        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", dpi=110)
        plt.close(fig)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    def render_trends(self) -> str:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import base64, io

        fig, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
        for dev_id, series in self.history.items():
            if series["temperature"]:
                axes[0].plot(series["temperature"], label=dev_id)
            if series["vibration"]:
                axes[1].plot(series["vibration"], label=dev_id)
        axes[0].set_title("Temperature Trend")
        axes[1].set_title("Vibration Trend")
        axes[0].legend(fontsize=6)
        axes[1].legend(fontsize=6)
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110)
        plt.close(fig)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    # --- Flask Web 服务 -------------------------------------------------
    def _build_app(self):
        from flask import Flask, jsonify, render_template_string
        app = Flask(__name__)

        @app.route("/")
        def index():
            return render_template_string(HTML_PAGE)

        @app.route("/api/state")
        def state():
            self.update_history()
            latest = self.handler.get_latest()
            devices = [
                {"id": d, "x": eq.x, "y": eq.y, "blocked": eq.blocked,
                 "readings": latest.get(d, {})}
                for d, eq in self.equipments.items()
            ]
            return jsonify({
                "devices": devices,
                "orders": [{"id": o.order_id, "name": o.product_name,
                            "progress": round(o.progress, 2)}
                           for o in self.orders],
                "layout_img": self.render_layout(),
                "trend_img": self.render_trends(),
            })

        return app

    def start(self) -> None:
        self._app = self._build_app()
        self._server_thread = threading.Thread(
            target=lambda: self._app.run(
                host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT,
                debug=False, use_reloader=False),
            daemon=True)
        self._server_thread.start()
        print(f"[dashboard] 仪表板已启动: "
              f"http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}")

    def stop(self) -> None:
        # Flask 开发服务器线程随 daemon 退出，这里保留接口以便优雅关闭
        pass


HTML_PAGE = """
<!doctype html>
<html><head><meta charset="utf-8"><title>Digital Twin Dashboard</title>
<style>
  body{font-family:Arial,sans-serif;margin:16px;background:#1e1e1e;color:#eee}
  h2{margin:0 0 12px}
  .wrap{display:flex;gap:16px;flex-wrap:wrap}
  .card{background:#2b2b2b;border-radius:8px;padding:12px}
  img{max-width:100%;border-radius:6px}
  table{border-collapse:collapse;width:100%}
  td,th{border:1px solid #444;padding:6px;font-size:13px}
</style></head>
<body>
<h2>数字孪生车间 · 实时仪表板</h2>
<div class="wrap">
  <div class="card"><h3>工厂布局</h3><img id="layout"/></div>
  <div class="card"><h3>传感器趋势</h3><img id="trend"/></div>
  <div class="card"><h3>工单进度</h3><table id="orders">
    <tr><th>工单号</th><th>产品</th><th>进度</th></tr></table></div>
</div>
<script>
async function refresh(){
  const r = await fetch('/api/state'); const s = await r.json();
  document.getElementById('layout').src = 'data:image/png;base64,'+s.layout_img;
  document.getElementById('trend').src = 'data:image/png;base64,'+s.trend_img;
  const tb = document.getElementById('orders');
  tb.innerHTML = '<tr><th>工单号</th><th>产品</th><th>进度</th></tr>' +
    s.orders.map(o=>`<tr><td>${o.id}</td><td>${o.name}</td><td>${o.progress}</td></tr>`).join('');
}
refresh(); setInterval(refresh, 1500);
</script>
</body></html>
"""
