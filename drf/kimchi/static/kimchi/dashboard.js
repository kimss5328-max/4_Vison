// SCR-002 관리자 페이지 (/dashboard/)

// ---------- 화면 요소 ----------
const userBtn = document.getElementById("user_btn");          // A-3
const logoutBtn = document.getElementById("logout");          // A-8
const statsMsg = document.getElementById("stats_msg");
const goldInfo = document.getElementById("gold_info");        // (12/31) 16-4 Gold 갱신 시각
const REFRESH_MS = 30000;                                     // (12/31) 30초마다 통계 다시 불러오기
const todayTitle = document.getElementById("today_title");    // A-4
const todaySummary = document.getElementById("today_summary");
const opsStatus = document.getElementById("ops_status");      // A-7
const dailyChart = document.getElementById("daily_chart");    // A-5
const dailyEmpty = document.getElementById("daily_empty");
const defectChart = document.getElementById("defect_chart");  // A-6
const defectEmpty = document.getElementById("defect_empty");
const dailyTip = document.getElementById("daily_tip");        // A-5 막대 설명 (12/15)
const defectTip = document.getElementById("defect_tip");      // A-6 막대 설명 (12/15)

const CHART_TEXT = "#c9c9d1";                                 // 그래프 글자색
const CLASSES = [                                             // A-6 클래스 7개: 이름·색 고정
  { id: 0, name: "나뭇잎·종이류",       color: "#60a5fa" },
  { id: 1, name: "플라스틱·돌·금속류",  color: "#f59e0b" },
  { id: 2, name: "나뭇가지류",          color: "#84cc16" },
  { id: 3, name: "벌레류",              color: "#f472b6" },
  { id: 4, name: "고무장갑",            color: "#22d3ee" },
  { id: 5, name: "병해·갈변",           color: "#a78bfa" },
  { id: 6, name: "파·고추",             color: "#f97316" },
];

let lastStats = null;                                         // 창 크기 바뀌면 다시 그리려고 보관

function getCsrfToken() {
  return document.querySelector("[name=csrfmiddlewaretoken]").value;
}


// ---------- A-3 작업자 페이지 이동, A-8 로그아웃 ----------
function goInspector() {
  window.location.href = "/inspector/";
}

async function logout() {
  logoutBtn.disabled = true;                                  // 두 번 눌러 요청이 겹치지 않게
  try {
    const res = await fetch("/accounts/logout/", { method: "POST", headers: { "X-CSRFToken": getCsrfToken() } });
    if (res.ok || res.status === 401) {                       // 401 = 이미 로그인이 풀림 → 결과는 같으니 성공으로 봄
      window.location.href = "/inspector/";
      return;
    }
  } catch (e) {}
  logoutBtn.textContent = "로그아웃 실패, 다시 누르기";        // 실패하면 이동하지 않고 다시 누를 수 있게
  logoutBtn.disabled = false;
}

userBtn.addEventListener("click", goInspector);
logoutBtn.addEventListener("click", logout);


// ---------- 통계 불러오기 (API-09) ----------
function toYmd(d) {                                           // Date → "2026-12-09"
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

async function loadStats() {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - 29);                          // 30일을 받아서 "검사한 날" 최근 7일을 고름
    let res;
  try {
    res = await fetch(`/dashboard/stats/?start=${toYmd(start)}&end=${toYmd(end)}`);
  } catch (e) {                                               // ① 서버에 닿지 못함 (서버 꺼짐, 네트워크)
    statsMsg.textContent = "서버에 연결하지 못했습니다. 잠시 뒤 새로고침해 주세요";
    return;                                                   // 이전 숫자·그래프는 지우지 않음
  }

  if (res.status === 401) {                                   // ② 로그인이 풀림 (10분 무요청) → 바로 사용자 페이지로
    window.location.href = "/inspector/";
    return;
  }

  let data = null;
  try {
    data = await res.json();
  } catch (e) {}                                              // 500 오류 페이지처럼 JSON이 아닌 응답

  if (!res.ok) {                                              // ③ 403·400·500: 서버 문구가 있으면 그대로
    statsMsg.textContent = data?.error?.message ?? "통계를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요";
    return;                                                   // 이전 숫자·그래프는 지우지 않음
  }

  statsMsg.textContent = "";                                  // 성공이면 안내 문구 지우기
  showGoldInfo(data);                                         // (12/31)
  lastStats = data;
  try {
    drawAll();
  } catch (e) {                                               // ④ 그리는 코드 오류는 연결 오류와 따로 안내
    console.error(e);
    statsMsg.textContent = "화면을 그리는 중 오류가 났습니다 (F12 Console 확인)";
  }
}


// (12/31) 16-4: 통계를 어디서 읽었는지와 Gold 갱신 시각 (예: "Gold 기준 · 12:41:03 갱신")
function showGoldInfo(data) {
  if (data.source === "gold" && data.gold) {
    const t = data.gold.generated_at.slice(11, 19);
    goldInfo.textContent = `Gold 기준 · ${t} 갱신 · 결과 ${data.gold.source_count}건`;
  } else {
    goldInfo.textContent = "운영 DB 기준 (Gold 준비 전)";
  }
}

function drawAll() {
  const data = lastStats;
  const days = data.daily.filter((d) => d.total_count > 0).slice(-7);   // 검사한 날 최근 7일
  const dates = days.map((d) => d.date);
  showTodaySummary(data.today);
  showOpsStatus(data.ops);
  showDailyChart(days);
  showDefectChart(dates, data.defects.filter((r) => dates.includes(r.date)));
}


// ---------- A-4 오늘의 검사 현황 (타일 6개) ----------
function addTile(label, value, color) {
  const tile = document.createElement("div");
  tile.className = "kpi";
  const l = document.createElement("span");
  l.className = "kpi-label";
  l.textContent = label;
  const v = document.createElement("b");
  v.className = `kpi-value ${color || ""}`;
  v.textContent = value;
  tile.append(l, v);
  todaySummary.appendChild(tile);
}

function showTodaySummary(t) {
  todayTitle.textContent = `오늘의 검사 현황 · ${t.date}`;
  todaySummary.textContent = "";
  const judged = t.ok_count + t.ng_count;                     // 불량 판정률 분모 = OK + NG
  const rate = judged === 0 ? "N/A" : `${((t.ng_count / judged) * 100).toFixed(1)}%`;   // 분모 0이면 N/A (03 KPI)
  addTile("전체", t.total_count);
  addTile("정상", t.ok_count, "ok");
  addTile("불량", t.ng_count, "ng");
  addTile("판정불가", t.unknown_count);
  addTile("불량 판정률", rate, judged === 0 ? "" : "ng");      // N/A는 빨간색 안 씀
  addTile("평균 추론", t.avg_inference_ms == null ? "-" : `${t.avg_inference_ms} ms`);   // 없으면 "-" (0 ms로 오해 방지)
}


// ---------- A-7 운영 현황 (이름 | 배지) ----------
function addStatusRow(name, small, badgeText, badgeColor) {
  const row = document.createElement("div");
  row.className = "status-row";
  const left = document.createElement("span");
  left.textContent = name;
  if (small) {
    const s = document.createElement("small");
    s.textContent = small;
    left.appendChild(s);
  }
  const badge = document.createElement("span");
  badge.className = `badge ${badgeColor}`;
  badge.textContent = badgeText;
  row.append(left, badge);
  currentGroup.appendChild(row);
}

let currentGroup = null;                                      // 지금 줄을 넣을 묶음 (AI 서버 / 모델 / 장치)

function addGroup(title) {                                    // 작은 제목 + 줄들을 한 묶음으로
  currentGroup = document.createElement("div");
  if (title) {
    const p = document.createElement("p");
    p.className = "ops-sub";
    p.textContent = title;
    currentGroup.appendChild(p);
  }
  opsStatus.appendChild(currentGroup);
}

function showOpsStatus(ops) {
  opsStatus.textContent = "";
  const up = ops.ai_server === "ok";
  addGroup("");
  addStatusRow("AI 서버", "", up ? "연결됨" : "연결 안 됨", up ? "ok" : "ng");
  addGroup("모델");
  // 12/15: 지금 쓰는 모델(ACTIVE)만 표시. 예전 모델(INACTIVE)은 DB에만 남김
  ops.models
    .filter((m) => m.status === "ACTIVE")
    .forEach((m) => addStatusRow(m.model_key, m.version, m.status, "ok"));
  // [12/10 Device 삭제] 장치 묶음은 표시하지 않는다
  // addGroup("장치");
  // ops.devices.forEach((d) => addStatusRow(d.device_code, "", d.device_type, "info"));
}


// ---------- A-5·A-6 쌓은 막대 그래프 ----------
// ghost = true 이면 기록이 없을 때 흐린 예시 모양 (숫자 없음)
function drawBars(canvas, title, labels, series, ghost, unit) {   // unit: 막대 설명 단위 "건"·"개" (12/15)
  canvas.segments = [];                                       // 막대 칸 위치 (마우스 설명용, 12/15)
  const W = canvas.clientWidth;                               // 화면에 보이는 크기 그대로 그림
  const H = canvas.clientHeight;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  ctx.font = "bold 16px sans-serif";                          // 제목
  ctx.fillStyle = "#fff";
  ctx.fillText(title, 16, 28);

  ctx.font = "12px sans-serif";                               // 범례 (넘치면 다음 줄)
  let lx = 16;
  let ly = 50;
  series.forEach((s) => {
    const w = ctx.measureText(s.name).width + 34;
    if (lx + w > W - 16) { lx = 16; ly += 18; }
    ctx.globalAlpha = ghost ? 0.35 : 1;
    ctx.fillStyle = s.color;
    ctx.fillRect(lx, ly - 10, 10, 10);
    ctx.globalAlpha = 1;
    ctx.fillStyle = CHART_TEXT;
    ctx.fillText(s.name, lx + 14, ly);
    lx += w;
  });

  const top = ly + 26;
  const bottom = H - 30;
  const left = 24;
  const right = W - 24;
  const totals = labels.map((_, i) => series.reduce((sum, s) => sum + s.values[i], 0));
  const max = Math.max(1, ...totals);
  const slot = (right - left) / Math.max(1, labels.length);
  const barW = Math.min(slot * 0.5, 48);

  labels.forEach((label, i) => {
    const x = left + i * slot + (slot - barW) / 2;
    let y = bottom;
    series.forEach((s) => {
      const h = (s.values[i] / max) * (bottom - top);
      ctx.globalAlpha = ghost ? 0.18 : 1;
      ctx.fillStyle = s.color;
      ctx.fillRect(x, y - h, barW, h);
      if (!ghost && s.values[i] > 0) {                        // 칸마다 이름·수 기억 (12/15)
        canvas.segments.push({ x, y: y - h, w: barW, h, label, name: s.name, color: s.color, value: s.values[i], unit });
      }
      y -= h;
    });
    ctx.globalAlpha = 1;
    ctx.fillStyle = CHART_TEXT;
    ctx.textAlign = "center";
    ctx.fillText(label, x + barW / 2, H - 10);                // 날짜
    if (!ghost) ctx.fillText(String(totals[i]), x + barW / 2, y - 6);   // 합계 숫자
    ctx.textAlign = "left";
  });
}

// ---------- A-5·A-6 막대에 마우스를 올리면 그 색의 이름·수 (12/15) ----------
function showTip(canvas, tip, e) {
  const r = canvas.getBoundingClientRect();
  const mx = e.clientX - r.left;
  const my = e.clientY - r.top;
  const seg = (canvas.segments || []).find(
    (s) => mx >= s.x && mx <= s.x + s.w && my >= s.y && my <= s.y + s.h
  );
  if (!seg) {
    tip.hidden = true;
    return;
  }
  tip.textContent = "";
  const dot = document.createElement("span");
  dot.className = "tip-dot";
  dot.style.background = seg.color;
  const text = document.createElement("span");
  text.textContent = `${seg.label} · ${seg.name} ${seg.value}${seg.unit}`;
  tip.append(dot, text);
  tip.hidden = false;
  const left = Math.min(mx + 14, r.width - tip.offsetWidth - 8);   // 오른쪽 끝을 넘지 않게
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${Math.max(8, my - tip.offsetHeight - 10)}px`;
}
dailyChart.addEventListener("mousemove", (e) => showTip(dailyChart, dailyTip, e));
defectChart.addEventListener("mousemove", (e) => showTip(defectChart, defectTip, e));
dailyChart.addEventListener("mouseleave", () => { dailyTip.hidden = true; });
defectChart.addEventListener("mouseleave", () => { defectTip.hidden = true; });

function exampleDates() {                                     // 예시 모양용: 오늘까지 7일
  const list = [];
  for (let k = 6; k >= 0; k--) {
    const d = new Date();
    d.setDate(d.getDate() - k);
    list.push(toYmd(d).slice(5));
  }
  return list;
}

function showDailyChart(days) {
  const ghost = days.length === 0;
  dailyEmpty.hidden = !ghost;
  const labels = ghost ? exampleDates() : days.map((d) => d.date.slice(5));
  const pick = (key, example) => (ghost ? example : days.map((d) => d[key]));
  drawBars(dailyChart, "날짜별 제품 검사 현황 (최근 7일)", labels, [
    { name: "정상",     color: "#4ade80", values: pick("ok_count",      [5, 6, 5, 7, 6, 6, 5]) },
    { name: "불량",     color: "#fb7185", values: pick("ng_count",      [2, 2, 3, 2, 2, 3, 2]) },
    { name: "판정불가", color: "#71717a", values: pick("unknown_count", [1, 1, 1, 1, 1, 1, 1]) },
  ], ghost, "건");                                              // 막대 설명 단위 (12/15)
}

function showDefectChart(dates, rows) {
  const ghost = rows.length === 0;
  defectEmpty.hidden = !ghost;
  const labels = ghost ? exampleDates() : dates.map((d) => d.slice(5));
  const example = [                                           // 예시 모양 (클래스 0~6)
    [1, 1, 1, 2, 1, 1, 1], [1, 1, 1, 1, 1, 2, 1], [0, 0, 1, 0, 1, 0, 0],
    [0, 1, 0, 1, 0, 1, 0], [0, 0, 0, 0, 0, 0, 0], [1, 1, 0, 1, 1, 1, 1], [0, 0, 1, 0, 0, 0, 0],
  ];
  const series = CLASSES.map((c) => ({
    name: `${c.id} ${c.name}`,
    color: c.color,
    values: ghost
      ? example[c.id]
      : dates.map((date) => {                                 // 이 날짜 + 이 클래스 검출 수
          const r = rows.find((x) => x.date === date && x.class_id === c.id);
          return r ? r.detect_count : 0;
        }),
  }));
  drawBars(defectChart, "불량 유형별 검출 현황 (최근 7일)", labels, series, ghost, "개");   // 막대 설명 단위 (12/15)
}


// ---------- 시작 ----------
window.addEventListener("resize", () => { if (lastStats) drawAll(); });   // 창 크기 바뀌면 다시 그림
loadStats();
setInterval(() => { if (!document.hidden) loadStats(); }, REFRESH_MS);   // (12/31) 16-4 자동 갱신 (탭이 보일 때만)