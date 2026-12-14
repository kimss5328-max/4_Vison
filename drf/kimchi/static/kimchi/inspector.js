// SCR-001 사용자 페이지 (/inspector/)

// ---------- 화면 요소 ----------
const adminBtn = document.getElementById("admin_btn");       // U-10
const loginBox = document.getElementById("login_box");       // U-6
const userId = document.getElementById("user_id");
const userPw = document.getElementById("user_pw");
const pwToggleBtn = document.getElementById("pw_toggle_btn");
const regBtn = document.getElementById("reg_account");
const loginBtn = document.getElementById("login");
const authMsg = document.getElementById("auth_msg");
const userBox = document.getElementById("user_box");         // U-6-1
const logoutBtn = document.getElementById("logout");
const folderOpen = document.getElementById("folder_open");   // U-9
const uploadMsg = document.getElementById("upload_msg");
const imgList = document.getElementById("img_list");         // U-5
const imgCount = document.getElementById("img_count");     // U-5 전체 장수 (12/14)
const pagePrev = document.getElementById("page_prev");       // U-5 페이지 이동 (12/14)
const pageNext = document.getElementById("page_next");
const pageInfo = document.getElementById("page_info");
const mainImg = document.getElementById("main_img");         // U-1
const imgName = document.getElementById("img_name");
const aiImg = document.getElementById("ai_img");             // U-4
const aiBtn = document.getElementById("ai_btn");             // U-2
const resultText = document.getElementById("result_text");   // U-8
const classList = document.getElementById("class_list");     // U-7
const classAll = document.getElementById("class_all");       // U-11

let selectedImageId = null;   // 검사할 이미지 id
let selectedLi = null;        // 목록에서 고른 줄
let currentPage = 1;          // 지금 보고 있는 목록 페이지 (API-03 ?page=, 20장씩) (12/14)
let totalPages = 1;

function getCsrfToken() {
  return document.querySelector("[name=csrfmiddlewaretoken]").value;
}


// ---------- 공통: 판정 → 배지 ----------
function badgeClass(decision) {
  if (decision === "OK") return "ok";
  if (decision === "NG") return "ng";
  if (decision === "UNKNOWN") return "unknown";
  return "pending";                                           // 아직 검사 전
}

function setBadge(badge, decision) {
  badge.className = `badge ${badgeClass(decision)}`;
  badge.textContent = decision ?? "검사 전";
}

function showDecision(decision) {                             // U-8: "검사 완료: NG" (NG만 색)
  resultText.textContent = "검사 완료: ";
  const span = document.createElement("span");
  span.className = badgeClass(decision);
  span.textContent = decision;
  resultText.appendChild(span);
}


// ---------- U-10 관리자 페이지 이동 ----------
function goDashboard() {
  window.location.href = "/dashboard/";
}
adminBtn.addEventListener("click", goDashboard);


// ---------- U-6 비밀번호 보기 / 숨기기 ----------
function togglePassword() {
  if (userPw.type === "password") {
    userPw.type = "text";
    pwToggleBtn.textContent = "숨기기";
    pwToggleBtn.setAttribute("aria-label", "비밀번호 숨기기");
  } else {
    userPw.type = "password";
    pwToggleBtn.textContent = "보기";
    pwToggleBtn.setAttribute("aria-label", "비밀번호 보기");
  }
}
pwToggleBtn.addEventListener("click", togglePassword);


// ---------- U-6 회원가입·로그인 (API-05·06), U-6-1 로그아웃 (API-07) ----------
function readAuthInput() {
  const username = userId.value.trim();
  const password = userPw.value;
  if (!username || !password) {
    authMsg.textContent = "아이디와 비밀번호를 입력해 주세요";
    return null;
  }
  return { username, password };
}

async function signup() {
  const body = readAuthInput();
  if (!body) return;
  regBtn.disabled = true;
  authMsg.textContent = "가입하는 중…";
  try {
    const res = await fetch("/accounts/signup/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      authMsg.textContent = data.error.message;
      return;
    }
    authMsg.textContent = "가입 완료. 로그인해 주세요";
    userPw.value = "";
  } catch (e) {
    authMsg.textContent = "서버에 연결할 수 없습니다";
  } finally {
    regBtn.disabled = false;
  }
}

async function login() {
  const body = readAuthInput();
  if (!body) return;
  loginBtn.disabled = true;
  authMsg.textContent = "로그인하는 중…";
  try {
    const res = await fetch("/accounts/login/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      authMsg.textContent = data.error.message;
      return;
    }
    location.reload();                                        // 새 CSRF 토큰 + 로그인 화면
  } catch (e) {
    authMsg.textContent = "서버에 연결할 수 없습니다";
  } finally {
    loginBtn.disabled = false;
  }
}

async function logout() {
  logoutBtn.disabled = true;
  try {
    await fetch("/accounts/logout/", { method: "POST", headers: { "X-CSRFToken": getCsrfToken() } });
  } catch (e) {}
  location.reload();
}

regBtn.addEventListener("click", signup);
loginBtn.addEventListener("click", login);
logoutBtn.addEventListener("click", logout);
userPw.addEventListener("keydown", (e) => { if (e.key === "Enter") login(); });   // 엔터로 로그인


// ---------- U-5 이미지 목록 (API-03, 20장씩) — 12/14 페이지 이동 추가 ----------
// page: 보여 줄 페이지 번호, "last"면 마지막 페이지 (업로드 직후 새 이미지 보기)
async function loadImageList(page = currentPage) {
  try {
    let res = await fetch(`/inspector/images/?page=${page === "last" ? 1 : page}`);
    let data = await res.json();
    if (res.status === 404 && page !== 1) return loadImageList(1);   // 없는 페이지 → 첫 페이지
    if (!res.ok) return;
    if (page === "last" && data.total_pages > 1) {
      res = await fetch(`/inspector/images/?page=${data.total_pages}`);
      data = await res.json();
      if (!res.ok) return;
    }

    currentPage = data.page;
    totalPages = data.total_pages;
    imgCount.textContent = `${data.count}장`;
    pageInfo.textContent = `${currentPage} / ${totalPages}`;
    pagePrev.disabled = currentPage <= 1;
    pageNext.disabled = currentPage >= totalPages;

    imgList.textContent = "";
    if (data.count === 0) {
      const li = document.createElement("li");
      li.textContent = "저장된 이미지가 없습니다";
      imgList.appendChild(li);
      return;
    }
    data.images.forEach((img) => {
      const li = document.createElement("li");
      const name = document.createElement("span");            // 파일명
      name.className = "name";
      name.textContent = img.original_name;
      name.title = img.original_name;                         // 길면 마우스 올려서 전체 보기
      const badge = document.createElement("span");           // 상태 배지
      setBadge(badge, img.decision);
      li.append(name, badge);
      li.addEventListener("click", () => selectImage(img, li));
      if (img.id === selectedImageId) {                       // 고른 이미지가 이 페이지에 있으면 표시 유지 (12/14)
        li.classList.add("selected");
        selectedLi = li;
      }
      imgList.appendChild(li);
    });
  } catch (e) {
    imgList.textContent = "목록을 불러오지 못했습니다";
  }
}
// 이전·다음 버튼 (12/14)
pagePrev.addEventListener("click", () => loadImageList(currentPage - 1));
pageNext.addEventListener("click", () => loadImageList(currentPage + 1));

function clearResult() {                                      // 다른 이미지를 고르면 결과 칸 비우기
  classList.textContent = "";
  classAll.textContent = "-";
  aiImg.getContext("2d").clearRect(0, 0, aiImg.width, aiImg.height);
}

function selectImage(img, li) {
  selectedLi = li;
  selectedImageId = img.id;
  mainImg.src = img.file_path;
  mainImg.alt = img.original_name;
  imgName.textContent = img.original_name;
  clearResult();
  imgList.querySelectorAll("li").forEach((x) => x.classList.remove("selected"));
  li.classList.add("selected");

  if (img.decision) {
    loadSavedResult(img.id);                                  // 검사한 이미지 → 저장된 결과 불러오기
  } else {
    resultText.textContent = "검사 대기";
  }
}

// 이미 검사한 이미지: API-04에 다시 보내면 AI를 다시 돌리지 않고 저장된 결과(200)를 돌려줌
async function loadSavedResult(imageId) {
  resultText.textContent = "검사 결과 불러오는 중…";
  try {
    const res = await fetch("/inspector/inspect/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ image_id: imageId, request_id: crypto.randomUUID() }),
    });
    const data = await res.json();
    if (imageId !== selectedImageId) return;                  // 그 사이 다른 이미지를 골랐으면 무시
    if (!res.ok) {
      resultText.textContent = data.error.message;
      return;
    }
    showResult(data);                                         // U-8, U-7, U-11, U-4 박스
  } catch (e) {
    resultText.textContent = "검사 결과를 불러오지 못했습니다";
  }
}

// ---------- U-9 폴더 업로드 (API-02) ----------
async function uploadImages() {
  const files = folderOpen.files;
  if (files.length === 0) {
    uploadMsg.textContent = "고른 파일이 없습니다";
    return;
  }
  const folderName = files[0].webkitRelativePath.split("/")[0] || "upload";

  // 같은 폴더 + 같은 파일명이 이미 서버에 있으면 빼기 (12/14: 페이지와 상관없이 그 폴더 전체를 받아 비교)
  let already;
  try {
    const res = await fetch(`/inspector/images/?folder_name=${encodeURIComponent(folderName)}`);
    const data = await res.json();
    if (!res.ok) {
      uploadMsg.textContent = data.error.message;
      folderOpen.value = "";
      return;
    }
    already = new Set(data.images.map((img) => img.original_name));
  } catch (e) {
    uploadMsg.textContent = "서버에 연결할 수 없습니다";
    folderOpen.value = "";
    return;
  }
  const newFiles = [...files].filter((f) => !already.has(f.name));
  const skipped = files.length - newFiles.length;

  if (newFiles.length === 0) {
    uploadMsg.textContent = `이미 올린 이미지입니다 (${skipped}장 모두 건너뜀)`;
    folderOpen.value = "";
    return;                                                   // 서버에 보내지 않음
  }

  const fd = new FormData();
  fd.append("folder_name", folderName);
  for (const f of newFiles) fd.append("images", f);

  uploadMsg.textContent = `이미지 ${newFiles.length}장을 업로드하는 중…`;
  try {
    const res = await fetch("/inspector/images/", {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
      body: fd,
    });
    const data = await res.json();
    if (!res.ok) {
      uploadMsg.textContent = data.error.message;
      return;
    }
    uploadMsg.textContent = skipped
      ? `새 이미지 ${data.count}장 저장, ${skipped}장은 이미 있어서 건너뜀`
      : `이미지 ${data.count}장을 저장했습니다`;
    await loadImageList("last");                              // 새 이미지는 목록 맨 끝 → 마지막 페이지 (12/14)
    const lastLi = imgList.lastElementChild;
    if (lastLi) lastLi.click();
  } catch (e) {
    uploadMsg.textContent = "서버에 연결할 수 없습니다";
  } finally {
    folderOpen.value = "";
  }
}
folderOpen.addEventListener("change", uploadImages);


// ---------- U-2 AI 추론 (API-04) → U-8, U-7, U-11, U-4 ----------
async function runInspect() {
  if (!selectedImageId) {
    resultText.textContent = "검사할 이미지를 선택하세요";
    return;
  }
  aiBtn.disabled = true;
  resultText.textContent = "이물검사 진행 중…";
  try {
    const res = await fetch("/inspector/inspect/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ image_id: selectedImageId, request_id: crypto.randomUUID() }),
    });
    const data = await res.json();
    if (!res.ok) {
      const prefix = res.status >= 502 ? "검사 실패: " : "";   // AI 서버 문제는 NG가 아니라 검사 실패
      resultText.textContent = prefix + data.error.message;
      return;
    }
    showResult(data);
  } catch (e) {
    resultText.textContent = "검사 실패: 서버에 연결할 수 없습니다";
  } finally {
    aiBtn.disabled = false;
  }
}
aiBtn.addEventListener("click", runInspect);

function showResult(data) {
  showDecision(data.decision);                                // U-8
  showClassList(data.class_list);                             // U-7
  classAll.textContent = data.class_all.message;              // U-11
  drawBoxes(data.detections);                                 // U-4
  if (selectedLi) setBadge(selectedLi.querySelector(".badge"), data.decision);   // 목록 배지도 바꾸기
}

function showClassList(items) {
  classList.textContent = "";
  if (items.length === 0) {
    const li = document.createElement("li");
    li.textContent = "검출된 클래스 없음";
    classList.appendChild(li);
    return;
  }
  items.forEach((c) => {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = `${c.class_id} ${c.label}`;
    const count = document.createElement("b");
    count.textContent = `${c.count}개`;
    li.append(name, count);
    classList.appendChild(li);
  });
}

function drawBoxes(detections) {
  const img = new Image();
  img.onload = () => {
    aiImg.width = img.naturalWidth;                           // 원본 크기 → box 좌표 그대로
    aiImg.height = img.naturalHeight;
    const ctx = aiImg.getContext("2d");
    ctx.drawImage(img, 0, 0);
    ctx.lineWidth = Math.max(3, img.naturalWidth / 400);
    ctx.font = `${Math.max(20, img.naturalWidth / 60)}px sans-serif`;
    detections.forEach((d) => {
      const [x1, y1, x2, y2] = d.box;
      ctx.strokeStyle = d.is_valid ? "#fb7185" : "#a1a1aa";
      ctx.setLineDash(d.is_valid ? [] : [10, 6]);             // 기준 미만은 회색 점선
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.fillStyle = ctx.strokeStyle;
      ctx.fillText(`${d.label} ${d.confidence.toFixed(2)}`, x1, Math.max(y1 - 6, 20));
    });
  };
  img.src = mainImg.src;
}


// ---------- 페이지 열 때: 로그인 상태면 목록 불러오기 ----------
if (!userBox.hidden) {
  loadImageList();
}