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

logoutBtn.addEventListener("click", () => {
  console.log("로그아웃 버튼 연결됨 (STEP 04에서 서버 연결)");
});