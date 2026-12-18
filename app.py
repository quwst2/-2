import json
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="青信号の通過台数シミュレーター", layout="centered")
st.title("青信号の通過台数シミュレーター")

col1, col2, col3 = st.columns(3)
with col1:
    b = st.number_input("青信号の時間 b (秒)", min_value=0.5, value=10.0, step=0.5)
with col2:
    g = st.selectbox(
        "加速度モード g",
        options=[1, 2],
        format_func=lambda x: "1: 加速度を変化 (k)" if x == 1 else "2: 加速度を一定 (q)",
    )
with col3:
    label = "増加割合 k" if g == 1 else "加速度 q"
    val = st.number_input(label, min_value=0.1, value=6.0, step=0.5)

times = []
cars = []
i = 0
while i < 200:
    L = 2 * (i + 1)
    T = (3 * L / val) ** (1 / 3) if g == 1 else (2 * L / val) ** (1 / 2)
    times.append(T)
    t_delay = times[0] * i * (1 / 2 )
    t_cross = times[0] if i == 0 else t_delay + times[i]
    cars.append({
        "num": i + 1,
        "L": L,
        "delay": t_delay,
        "cross": t_cross,
        "passed": t_cross < b,
    })
    if t_cross >= b:
        break
    i += 1

passed_count = i
st.metric("青信号のうちに通れる台数", f"{passed_count} 台")

payload = json.dumps({"b": b, "g": g, "val": val, "cars": cars})

html = f"""
<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8" />
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; color: #1e293b; }}
  .bar {{ display: flex; gap: 8px; align-items: center; margin-bottom: 8px; flex-wrap: wrap; }}
  button {{ padding: 6px 12px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; cursor: pointer; font-size: 13px; }}
  button.primary {{ background: #2563eb; color: #fff; border-color: #2563eb; }}
  .stat {{ font-size: 13px; color: #334155; margin-left: auto; }}
  canvas {{ width: 100%; height: 220px; border: 1px solid #e2e8f0; border-radius: 8px; background: #f8fafc; }}
</style>
</head>
<body>
  <div class="bar">
    <button id="play" class="primary">再生</button>
    <button id="pause">一時停止</button>
    <button id="reset">最初から</button>
    <span id="stat" class="stat"></span>
  </div>
  <canvas id="cv" width="700" height="220"></canvas>
  <script>
    const DATA = {payload};
    const APPROACH = 3.0;
    const AFTER = 2.0;
    const totalSim = APPROACH + DATA.b + AFTER;

    const cv = document.getElementById("cv");
    const ctx = cv.getContext("2d");
    const stat = document.getElementById("stat");

    let simT = 0;
    let running = true;
    let lastTs = null;

    const maxL = Math.max(...DATA.cars.map(c => c.L), 10);
    const stopX = 480;
    const pxPerM = Math.min(18, 360 / maxL);

    function carPos(car, t) {{
      if (t < APPROACH) {{
        const u = Math.max(0, t / APPROACH);
        const ease = 1 - Math.pow(1 - u, 3);
        const startOffset = maxL + 10;
        return -(startOffset - (startOffset - car.L) * ease);
      }}
      const tg = t - APPROACH;
      const tau = Math.max(0, tg - car.delay);
      const s = DATA.g === 1
        ? (DATA.val * Math.pow(tau, 3)) / 3
        : (DATA.val * Math.pow(tau, 2)) / 2;
      if (!car.passed && tg >= DATA.b) {{
        const tauStop = Math.max(0, DATA.b - car.delay);
        const sStop = DATA.g === 1
          ? (DATA.val * Math.pow(tauStop, 3)) / 3
          : (DATA.val * Math.pow(tauStop, 2)) / 2;
        return Math.min(-0.6, -car.L + sStop);
      }}
      return -car.L + s;
    }}

    function draw() {{
      ctx.clearRect(0, 0, cv.width, cv.height);
      const isGreen = simT >= APPROACH && simT < APPROACH + DATA.b;

      // Road
      ctx.fillStyle = "#e2e8f0";
      ctx.fillRect(0, 110, cv.width, 64);

      // Stop line
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(stopX, 110);
      ctx.lineTo(stopX, 174);
      ctx.stroke();

      // Signal light
      ctx.fillStyle = "#1e293b";
      ctx.fillRect(stopX - 16, 26, 32, 64);
      ctx.beginPath();
      ctx.arc(stopX, 44, 9, 0, Math.PI * 2);
      ctx.fillStyle = isGreen ? "#475569" : "#ef4444";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(stopX, 72, 9, 0, Math.PI * 2);
      ctx.fillStyle = isGreen ? "#22c55e" : "#475569";
      ctx.fill();

      // Cars
      DATA.cars.forEach(car => {{
        const posM = carPos(car, simT);
        const x = stopX + posM * pxPerM;
        const w = Math.max(14, pxPerM * 1.3);
        ctx.fillStyle = car.passed ? "#2563eb" : "#94a3b8";
        ctx.fillRect(x - w, 128, w, 28);
        ctx.fillStyle = "#ffffff";
        ctx.font = "10px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(String(car.num), x - w / 2, 146);
      }});

      if (simT < APPROACH) {{
        stat.textContent = `赤信号（停止線へ接近中）: 残り ${{(APPROACH - simT).toFixed(1)}} 秒`;
      }} else if (isGreen) {{
        stat.textContent = `青信号経過: ${{(simT - APPROACH).toFixed(2)}} / ${{DATA.b.toFixed(1)}} 秒`;
      }} else {{
        stat.textContent = `赤信号に戻りました（青信号 ${{DATA.b.toFixed(1)}} 秒終了）`;
      }}
    }}

    function loop(ts) {{
      if (lastTs !== null && running) {{
        simT += (ts - lastTs) / 1000;
        if (simT > totalSim) simT = totalSim;
      }}
      lastTs = ts;
      draw();
      requestAnimationFrame(loop);
    }}

    document.getElementById("play").onclick = () => {{ running = true; }};
    document.getElementById("pause").onclick = () => {{ running = false; }};
    document.getElementById("reset").onclick = () => {{ simT = 0; running = true; }};
    requestAnimationFrame(loop);
  </script>
</body>
</html>
"""

components.html(html, height=280)
