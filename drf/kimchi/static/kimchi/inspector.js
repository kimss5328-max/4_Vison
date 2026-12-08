// SCR-001 사용자 페이지
console.log("inspector.js 로드됨");
//fetch("/accounts/login/", {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value}, body: JSON.stringify({username: "worker01", password: "5678"})}).then(r => r.json()).then(console.log)
//fetch("/accounts/logout/", {method: "POST", headers: {"X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value}}).then(r => r.json()).then(console.log)

// 3-1. U-2 AI 추론 버튼 → U-8 판정 결과 문구 바꾸기 (API 없이)
const aiBtn = document.getElementById("ai_btn");
const resultText = document.getElementById("result_text");

aiBtn.addEventListener("click", () => {
  resultText.textContent = "버튼 연결 성공";
});

// 3-2. U-6 비밀번호 보기 버튼 → 비밀번호 보이기 / 가리기 (서버 요청 없음)
const userPw = document.getElementById("user_pw");
const pwToggleBtn = document.getElementById("pw_toggle_btn");

function togglePassword() {
  if (userPw.type === "password") {
    userPw.type = "text";                                  // 글자 보이기
    pwToggleBtn.textContent = "숨기기";
    pwToggleBtn.setAttribute("aria-label", "비밀번호 숨기기");
  } else {
    userPw.type = "password";                              // 다시 가리기
    pwToggleBtn.textContent = "보기";
    pwToggleBtn.setAttribute("aria-label", "비밀번호 보기");
  }
}

pwToggleBtn.addEventListener("click", togglePassword);


// 3-3. 서버가 필요한 버튼들 — 지금은 연결 확인 문구만 (실제 동작은 STEP 04)
const regBtn = document.getElementById("reg_account");
const loginBtn = document.getElementById("login");
const logoutBtn = document.getElementById("logout");
const folderOpen = document.getElementById("folder_open");
const authMsg = document.getElementById("auth_msg");
const uploadMsg = document.getElementById("upload_msg");

regBtn.addEventListener("click", () => {
  authMsg.textContent = "회원가입 버튼 연결됨 (STEP 04에서 서버 연결)";
});

loginBtn.addEventListener("click", () => {
  authMsg.textContent = "로그인 버튼 연결됨 (STEP 04에서 서버 연결)";
});

logoutBtn.addEventListener("click", () => {
  console.log("로그아웃 버튼 연결됨 (STEP 04에서 서버 연결)");
});

folderOpen.addEventListener("change", () => {
  uploadMsg.textContent = `폴더에서 파일 ${folderOpen.files.length}개를 골랐습니다 (STEP 04에서 업로드)`;
});


// 3-4. U-10 관리자 페이지 버튼 → /dashboard/로 이동 (관리자에게만 보임, 서버가 다시 권한 확인)
const adminBtn = document.getElementById("admin_btn");

function goDashboard() {
  window.location.href = "/dashboard/";
}

adminBtn.addEventListener("click", goDashboard);