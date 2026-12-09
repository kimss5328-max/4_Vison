// SCR-002 관리자 페이지 — STEP 02: 파일 연결 확인만. 이벤트는 STEP 03에서 추가
console.log("dashboard.js 로드됨");

// 3-4. A-3 사용자 페이지 버튼 → /inspector/로 이동
const userBtn = document.getElementById("user_btn");

function goInspector() {
  window.location.href = "/inspector/";
}

userBtn.addEventListener("click", goInspector);

// A-8 로그아웃 — 지금은 연결 확인 문구만 (실제 동작은 STEP 04)
const logoutBtn = document.getElementById("logout");

function getCsrfToken() {
  return document.querySelector("[name=csrfmiddlewaretoken]").value;
}

async function logout() {
  logoutBtn.disabled = true;
  try {
    await fetch("/accounts/logout/", {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
    });
  } catch (e) {}
  window.location.href = "/inspector/";                    // 관리자 페이지는 로그아웃하면 사용자 페이지로
}

logoutBtn.addEventListener("click", logout);


// 12-5. 관리자 통계 (API-09) → A-4 오늘 현황, A-5 날짜별, A-6 불량 유형별, A-7 운영 현황
const statsMsg = document.getElementById("stats_msg");
const todaySummary = document.getElementById("today_summary");
const dailyChart = document.getElementById("daily_chart");
const defectChart = document.getElementById("defect_chart");
const opsStatus = document.getElementById("ops_status");

async function loadStats() {
  statsMsg.textContent = "통계를 불러오는 중…";
  try {
    const res = await fetch("/dashboard/stats/");               // 기간 없으면 오늘까지 최근 7일
    const data = await res.json();
    if (!res.ok) {
      statsMsg.textContent = data.error.message;
      return;
    }
    showTodaySummary(data.today);
    showDailyChart(data.daily);
    showDefectChart(data.defects);
    showOpsStatus(data.ops);
    statsMsg.textContent = "";
  } catch (e) {
    statsMsg.textContent = "통계를 불러오지 못했습니다";
  }
}

function addLine(box, text) {                                   // 칸에 글자 한 줄 붙이기
  const p = document.createElement("p");
  p.textContent = text;
  box.appendChild(p);
}

function showTodaySummary(t) {
  todaySummary.textContent = "";
  const judged = t.ok_count + t.ng_count;                       // 불량 판정률 분모 = OK + NG (03 KPI)
  const rate = judged === 0 ? "N/A" : `${((t.ng_count / judged) * 100).toFixed(1)}%`;
  addLine(todaySummary, `오늘의 검사 현황 (${t.date})`);
  addLine(todaySummary, `전체 ${t.total_count}건`);
  addLine(todaySummary, `정상 ${t.ok_count} · 불량 ${t.ng_count} · 판정불가 ${t.unknown_count}`);
  addLine(todaySummary, `불량 판정률 ${rate}`);
  addLine(todaySummary, `평균 추론 시간 ${t.avg_inference_ms ?? "-"} ms`);
}

function drawBars(canvas, title, labels, series) {               // 간단한 쌓은 막대 (Chart.js 전 임시)
  canvas.width = 800;
  canvas.height = 400;
  const ctx = canvas.getContext("2d");
  ctx.font = "16px sans-serif";
  ctx.fillStyle = "#000";
  ctx.fillText(title, 10, 24);
  const totals = labels.map((_, i) => series.reduce((sum, s) => sum + s.values[i], 0));
  const max = Math.max(1, ...totals);
  const barW = 700 / Math.max(1, labels.length);
  labels.forEach((label, i) => {
    const x = 60 + i * barW;
    let y = 360;
    series.forEach((s) => {
      const h = (s.values[i] / max) * 300;
      ctx.fillStyle = s.color;
      ctx.fillRect(x, y - h, barW * 0.6, h);
      y -= h;
    });
    ctx.fillStyle = "#000";
    ctx.fillText(label, x, 385);
    ctx.fillText(String(totals[i]), x, y - 6);
  });
  series.forEach((s, k) => {                                    // 범례
    ctx.fillStyle = s.color;
    ctx.fillRect(480 + k * 105, 12, 14, 14);
    ctx.fillStyle = "#000";
    ctx.fillText(s.name, 498 + k * 105, 24);
  });
}

function showDailyChart(daily) {
  drawBars(dailyChart, "날짜별 제품 검사 현황", daily.map((d) => d.date.slice(5)), [
    { name: "정상", color: "#4caf50", values: daily.map((d) => d.ok_count) },
    { name: "불량", color: "#e53935", values: daily.map((d) => d.ng_count) },
    { name: "판정불가", color: "#9e9e9e", values: daily.map((d) => d.unknown_count) },
  ]);
}

function showDefectChart(defects) {
  const sum = {};                                               // 날짜별 줄을 클래스별 합계로 묶기
  defects.forEach((d) => {
    const key = `${d.class_id} ${d.label}`;
    sum[key] = (sum[key] || 0) + d.detect_count;
  });
  const labels = Object.keys(sum);
  drawBars(defectChart, "불량 유형별 검출 현황 (기간 합계)", labels, [
    { name: "검출 수", color: "#e53935", values: labels.map((k) => sum[k]) },
  ]);
}

function showOpsStatus(ops) {
  opsStatus.textContent = "";
  addLine(opsStatus, `AI 서버: ${ops.ai_server === "ok" ? "연결됨" : "연결 안 됨"}`);
  ops.models.forEach((m) => addLine(opsStatus, `모델 ${m.model_key} ${m.version} (${m.status})`));
  ops.devices.forEach((d) => addLine(opsStatus, `장치 ${d.device_code} (${d.device_type})`));
}

loadStats();                                                    // 페이지 열리면 바로 한 번