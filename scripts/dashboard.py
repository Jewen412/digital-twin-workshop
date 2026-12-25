# -*- coding: utf-8 -*-
"""
dashboard.py —— 实时数字孪生仪表板（评分 F）
=====================================================================
布局：
  - 顶部：Three.js 3D 车间模型（设备按工位坐标建模，状态变色，可旋转/缩放）；
  - 底部：传感器趋势子图（温度/振动折线）+ 工单进度。
  - 实时刷新：从 MqttHandler 读取最新读数，3D 场景与图表按节拍更新。

实现方式：Flask 提供 Web 页面与本地静态资源（three.js 已打包到 static/），
matplotlib 渲染趋势图为图片；离线 mock 模式下同样可跑。
"""

import os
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
        app = Flask(
            __name__,
            static_folder=os.path.join(config.BASE_DIR, "static"),
            static_url_path="/static",
        )

        @app.route("/")
        def index():
            return render_template_string(HTML_PAGE)

        @app.route("/api/state")
        def state():
            self.update_history()
            latest = self.handler.get_latest()
            devices = [
                {"id": d, "kind": eq.kind, "x": eq.x, "y": eq.y,
                 "blocked": eq.blocked, "readings": latest.get(d, {})}
                for d, eq in self.equipments.items()
            ]
            return jsonify({
                "devices": devices,
                "orders": [{"id": o.order_id, "name": o.product_name,
                            "progress": round(o.progress, 2)}
                           for o in self.orders],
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
<link rel="icon" href="data:,">
<style>
  body{font-family:Arial,sans-serif;margin:16px;background:#1e1e1e;color:#eee}
  h2{margin:0 0 12px}
  .wrap{display:flex;gap:16px;flex-wrap:wrap}
  .card{background:#2b2b2b;border-radius:8px;padding:12px}
  #scene3d{width:100%;height:500;border-radius:6px;overflow:hidden}
  img{max-width:100%;border-radius:6px}
  table{border-collapse:collapse;width:100%}
  td,th{border:1px solid #444;padding:6px;font-size:13px}
  .legend{display:flex;gap:18px;margin-top:8px;font-size:13px}
  .dot{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px}
  .g{background:#5cb85c}.r{background:#d9534f}
</style>
<script type="importmap">
{ "imports": { "three": "/static/three.module.js" } }
</script>
</head>
<body>
<h2>数字孪生车间 · 3D 实时模型</h2>
<div class="card">
  <div id="scene3d"></div>
  <div class="legend">
    <span><span class="dot g"></span>正常运行</span>
    <span><span class="dot r"></span>告警禁用</span>
    <span>拖拽旋转 · 滚轮缩放 · 右键平移</span>
  </div>
</div>
<div class="wrap" style="margin-top:16px">
  <div class="card"><h3>传感器趋势</h3><img id="trend"/></div>
  <div class="card"><h3>工单进度</h3><table id="orders">
    <tr><th>工单号</th><th>产品</th><th>进度</th></tr></table></div>
</div>

<script type="module">
import * as THREE from 'three';
import { OrbitControls } from '/static/OrbitControls.js';

const container = document.getElementById('scene3d');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x1e1e1e);

const camera = new THREE.PerspectiveCamera(55, container.clientWidth / 500, 0.1, 500);
camera.position.set(30, 38, 50);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(container.clientWidth, 500);
renderer.setPixelRatio(window.devicePixelRatio);
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(30, 0, 22.5);
controls.enableDamping = true;

scene.add(new THREE.AmbientLight(0xffffff, 0.65));
const dirLight = new THREE.DirectionalLight(0xffffff, 0.9);
dirLight.position.set(20, 40, 20);
scene.add(dirLight);

const grid = new THREE.GridHelper(60, 30, 0x555555, 0x333333);
grid.position.set(30, 0, 22.5);
scene.add(grid);

const machines = {};

function colorFor(blocked) { return blocked ? 0xd9534f : 0x5cb85c; }

function makeLabel(text) {
  const c = document.createElement('canvas');
  c.width = 160; c.height = 40;
  const x = c.getContext('2d');
  x.fillStyle = '#eee'; x.font = 'bold 20px sans-serif'; x.textAlign = 'center';
  x.fillText(text, 80, 26);
  const tex = new THREE.CanvasTexture(c);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false }));
  sp.scale.set(7, 1.75, 1);
  return sp;
}

function makeMachine(kind, id) {
  const g = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color: 0x5cb85c, roughness: 0.6, metalness: 0.2 });
  const gray = new THREE.MeshStandardMaterial({ color: 0x888888, roughness: 0.5 });

  if (kind === 'cnc') {
    const body = new THREE.Mesh(new THREE.BoxGeometry(3, 2.2, 3), mat);
    body.position.y = 1.1; g.add(body);
    const head = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 1.2, 16), gray);
    head.position.y = 2.8; g.add(head);
  } else if (kind === 'cmm') {
    const colGeo = new THREE.BoxGeometry(0.5, 3, 0.5);
    const c1 = new THREE.Mesh(colGeo, mat); c1.position.set(-1.5, 1.5, 0);
    const c2 = new THREE.Mesh(colGeo, mat); c2.position.set(1.5, 1.5, 0);
    const beam = new THREE.Mesh(new THREE.BoxGeometry(3.5, 0.5, 0.5), mat);
    beam.position.y = 3;
    g.add(c1, c2, beam);
  } else if (kind === 'warehouse') {
    const body = new THREE.Mesh(new THREE.BoxGeometry(3, 3.4, 3), mat);
    body.position.y = 1.7; g.add(body);
  } else if (kind === 'finished_belt') {
    const body = new THREE.Mesh(new THREE.BoxGeometry(5, 0.8, 1.2), mat);
    body.position.y = 0.4; g.add(body);
  } else { // raw_buffer
    const body = new THREE.Mesh(new THREE.BoxGeometry(3, 1, 2), mat);
    body.position.y = 0.5; g.add(body);
  }
  const label = makeLabel(id);
  label.position.y = 4.2; g.add(label);
  g.userData.mat = mat;
  return g;
}

function buildMachines(devices) {
  devices.forEach(d => {
    if (machines[d.id]) return;
    const m = makeMachine(d.kind, d.id);
    m.position.set(d.x, 0, d.y);
    scene.add(m);
    machines[d.id] = m;
  });
}

function updateMachines(devices) {
  devices.forEach(d => {
    const m = machines[d.id];
    if (!m) return;
    m.userData.mat.color.setHex(colorFor(d.blocked));
  });
}

async function refresh() {
  const r = await fetch('/api/state');
  const s = await r.json();
  buildMachines(s.devices);
  updateMachines(s.devices);
  document.getElementById('trend').src = 'data:image/png;base64,' + s.trend_img;
  document.getElementById('orders').innerHTML =
    '<tr><th>工单号</th><th>产品</th><th>进度</th></tr>' +
    s.orders.map(o => `<tr><td>${o.id}</td><td>${o.name}</td><td>${o.progress}</td></tr>`).join('');
}
refresh();
setInterval(refresh, 1500);

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

window.addEventListener('resize', () => {
  camera.aspect = container.clientWidth / 500;
  camera.updateProjectionMatrix();
  renderer.setSize(container.clientWidth, 500);
});
</script>
</body></html>
"""
