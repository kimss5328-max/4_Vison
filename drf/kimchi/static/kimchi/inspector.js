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
const imgSearch = document.getElementById("img_search");     // U-5 검색 (12/15)
const imgPrev = document.getElementById("img_prev");         // U-2 아래 ◀ 이전 이미지 (12/15)
const imgNext = document.getElementById("img_next");         // U-2 아래 ▶ 다음 이미지 (12/15)
const mainImg = document.getElementById("main_img");         // U-1
const imgName = document.getElementById("img_name");
const aiImg = document.getElementById("ai_img");             // U-4
const aiBtn = document.getElementById("ai_btn");             // U-2
const resultText = document.getElementById("result_text");   // U-8
const classList = document.getElementById("class_list");     // U-7
const classAll = document.getElementById("class_all");       // U-11
const jobState = document.getElementById("job_state");       // U-8 상태 줄 (12/16 비동기)
const recheckBtn = document.getElementById("recheck_btn");   // U-8 결과 다시 확인 (12/16)

let selectedImageId = null;   // 검사할 이미지 id
let selectedLi = null;        // 목록에서 고른 줄
let selectedImg = null;       // 목록에서 고른 이미지 정보 (12/15: 검사 후 판정을 여기에도 적음)
let currentPage = 1;          // 지금 보고 있는 목록 페이지 (API-03 ?page=, 20장씩) (12/14)
let totalPages = 1;
const openJobs = new Map();   // 아직 결과를 못 받은 검사: image_id → {jobId, img, li, clickAt, acceptedAt, lastStatus, late} (12/16)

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


// ---------- U-5 이미지 목록 (API-03, 20장씩) — 12/14 페이지 이동, 12/15 검색 ----------
const PAGE_SIZE = 20;         // 한 페이지 장수, 서버 IMAGE_PAGE_SIZE와 같게 (검색 결과 나눌 때, 12/15)
let shownImages = [];         // 지금 목록에 보이는 이미지들 (이전·다음 이미지 버튼용, 12/15)
let searchWord = "";          // 검색어 (12/15). 비어 있으면 서버 페이지 그대로
let searchResult = [];        // 검색 중이면 걸러 낸 전체 목록 (12/15)

// page: 보여 줄 페이지 번호, "last"면 마지막 페이지 (업로드 직후 새 이미지 보기)
async function loadImageList(page = currentPage) {
  if (searchWord) return showSearchPage(page);                // 검색 중이면 걸러 낸 목록에서 (12/15)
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
    renderList(data.images, data.page, data.total_pages, `${data.count}장`, "저장된 이미지가 없습니다");
  } catch (e) {
    imgList.textContent = "목록을 불러오지 못했습니다";
  }
}

// 목록 그리기 (서버 페이지·검색 결과 둘 다 이 함수로, 12/15)
function renderList(images, page, total, countText, emptyText) {
  currentPage = page;
  totalPages = total;
  shownImages = images;
  imgCount.textContent = countText;
  pageInfo.textContent = `${currentPage} / ${totalPages}`;
  pagePrev.disabled = currentPage <= 1;
  pageNext.disabled = currentPage >= totalPages;

  imgList.textContent = "";
  if (images.length === 0) {
    const li = document.createElement("li");
    li.textContent = emptyText;
    imgList.appendChild(li);
  }
  images.forEach((img) => {
    const li = document.createElement("li");
    const name = document.createElement("span");              // 파일명
    name.className = "name";
    name.textContent = img.original_name;
    name.title = img.original_name;                           // 길면 마우스 올려서 전체 보기
    const badge = document.createElement("span");             // 상태 배지
    setBadge(badge, img.decision);
    li.append(name, badge);
    li.addEventListener("click", () => selectImage(img, li));
    if (img.id === selectedImageId) {                         // 고른 이미지가 이 페이지에 있으면 표시 유지 (12/14)
      li.classList.add("selected");
      selectedLi = li;
    }
    imgList.appendChild(li);
  });
  updateMoveButtons();
}

// 이전·다음 버튼 (12/14)
pagePrev.addEventListener("click", () => loadImageList(currentPage - 1));
pageNext.addEventListener("click", () => loadImageList(currentPage + 1));

// ---------- U-5 검색 (12/15): 전체 목록을 한 번 받아 화면에서 파일명으로 거름 ----------
// 이미지가 많아지면(수천 장) 서버에서 찾는 방식(API-03 ?q=)으로 바꾼다
async function runSearch() {
  searchWord = imgSearch.value.trim().toLowerCase();
  if (!searchWord) return loadImageList(1);                   // 검색어를 지우면 원래 목록 1쪽
  try {
    const res = await fetch("/inspector/images/");            // page 없이 = 전체 목록
    const data = await res.json();
    if (!res.ok) return;
    searchResult = data.images.filter((img) => img.original_name.toLowerCase().includes(searchWord));
    showSearchPage(1);
  } catch (e) {
    imgList.textContent = "목록을 불러오지 못했습니다";
  }
}

function showSearchPage(page) {                              // 검색 결과를 20장씩 나눠 보여 주기 (12/15)
  const total = Math.max(1, Math.ceil(searchResult.length / PAGE_SIZE));
  const p = page === "last" ? total : Math.min(Math.max(1, page), total);
  renderList(searchResult.slice((p - 1) * PAGE_SIZE, p * PAGE_SIZE), p, total,
             `검색 ${searchResult.length}장`, "찾는 이미지가 없습니다");
}

let searchTimer = null;
imgSearch.addEventListener("input", () => {                   // 글자를 칠 때마다가 아니라 멈추고 0.3초 뒤에 (12/15)
  clearTimeout(searchTimer);
  searchTimer = setTimeout(runSearch, 300);
});

// ---------- U-2 아래 ◀ ▶ 이전·다음 이미지 (12/15): 목록 순서대로 옮겨 가며 바로 AI 추론 ----------
async function moveImage(step) {
  let i = shownImages.findIndex((img) => img.id === selectedImageId);
  if (i === -1) i = step > 0 ? -1 : shownImages.length;       // 고른 이미지가 이 페이지에 없으면 처음·끝부터
  const next = i + step;
  if (next >= 0 && next < shownImages.length) {
    imgList.children[next].click();
    return;
  }
  if (step > 0 && currentPage < totalPages) {                 // 페이지 끝 → 다음 페이지 첫 이미지
    await loadImageList(currentPage + 1);
    if (imgList.firstElementChild) imgList.firstElementChild.click();
  } else if (step < 0 && currentPage > 1) {                   // 페이지 처음 → 이전 페이지 마지막 이미지
    await loadImageList(currentPage - 1);
    if (imgList.lastElementChild) imgList.lastElementChild.click();
  }
}

function updateMoveButtons() {                                // 맨 처음·맨 끝이면 ◀ ▶ 흐리게 (12/15)
  const i = shownImages.findIndex((img) => img.id === selectedImageId);
  const none = shownImages.length === 0;
  imgPrev.disabled = none || (i <= 0 && currentPage <= 1);
  imgNext.disabled = none || (i === shownImages.length - 1 && currentPage >= totalPages);
}
imgPrev.addEventListener("click", () => moveImage(-1));      // ◀ (12/15)
imgNext.addEventListener("click", () => moveImage(1));       // ▶ (12/15)

function clearResult() {                                      // 다른 이미지를 고르면 결과 칸 비우기
  resultText.className = "";                                  // (12/16) 늦어짐 노란색 지우기
  hideJobState();                                             // (12/16)
  recheckBtn.hidden = true;                                   // (12/16)
  classList.textContent = "";
  classAll.textContent = "-";
  aiImg.getContext("2d").clearRect(0, 0, aiImg.width, aiImg.height);
}

function selectImage(img, li) {
  selectedLi = li;
  selectedImg = img;                                          // (12/15)
  selectedImageId = img.id;
  mainImg.src = img.file_path;
  mainImg.alt = img.original_name;
  imgName.textContent = img.original_name;
  clearResult();
  imgList.querySelectorAll("li").forEach((x) => x.classList.remove("selected"));
  li.classList.add("selected");
  updateMoveButtons();                                        // ◀ ▶ 상태 맞추기 (12/15)

  const job = openJobs.get(img.id);                           // (12/16) 검사 중이거나 늦어진 이미지
  if (img.decision) {
    loadSavedResult(img.id);                                  // 검사한 이미지 → 저장된 결과 불러오기
  } else if (job && job.late) {
    showLate(job.lastStatus);                                 // 60초 넘은 검사 → 다시 확인 버튼 (12/16)
  } else if (job) {
    showWaiting(job.lastStatus, secondsSince(job.acceptedAt)); // 아직 기다리는 중 (12/16)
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

// ---------- U-9 이미지 업로드 (API-02) — 12/15: 폴더 선택 → 사진 선택 ----------
const UPLOAD_FOLDER = "upload";   // 서버에 저장되는 폴더 이름 (12/15)
const UPLOAD_MAX_FILES = 100;     // 한 번에 보낼 수 있는 장수 = Django DATA_UPLOAD_MAX_NUMBER_FILES 기본값 (12/16)
async function uploadImages() {
  const files = folderOpen.files;
  if (files.length === 0) {
    uploadMsg.textContent = "고른 파일이 없습니다";
    return;
  }
  // 사진 선택은 브라우저가 폴더 이름을 알려 주지 않음 → 폴더 이름은 "upload" 하나로 고정 (12/15)
  // 파일명이 촬영 시각(250411_111004245983.jpg)이라 겹칠 일이 거의 없음
  const folderName = UPLOAD_FOLDER;

  // 같은 파일명이 이미 서버에 있으면 빼기 (12/14: 페이지와 상관없이 전체를 받아 비교)
  // 12/15: 폴더 이름이 upload로 고정 → 예전에 폴더(kimchi_img 등)로 올린 사진도 걸러지게 폴더와 상관없이 파일명만 비교
  let already;
  try {
    const res = await fetch("/inspector/images/");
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

  // 100장 넘게 보내면 Django가 400(HTML)을 돌려줘서 "서버에 연결할 수 없습니다"로 보였음 → 보내기 전에 막기 (12/16)
  if (newFiles.length > UPLOAD_MAX_FILES) {
    uploadMsg.textContent = `한 번에 ${UPLOAD_MAX_FILES}장까지 올릴 수 있어요. 새 사진 ${newFiles.length}장을 나눠서 골라 주세요`;
    folderOpen.value = "";
    return;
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
    const skippedAll = skipped + (data.skipped || 0);          // 화면에서 뺀 것 + 서버가 뺀 것 (12/15)
    uploadMsg.textContent = skippedAll
      ? `새 이미지 ${data.count}장 저장, ${skippedAll}장은 이미 있어서 건너뜀`
      : `이미지 ${data.count}장을 저장했습니다`;
    imgSearch.value = "";                                     // 검색 중이었으면 풀고 (12/15)
    searchWord = "";                                          // (12/15)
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


// ---------- (12/30) 74번 카메라 촬영 후 검사 (16-03 STEP 6) ----------
// 버튼 한 번: ① Windows 촬영 서버에 촬영 요청 → ② 받은 JPG를 기존 업로드 API(API-02)로 저장
//            → ③ 목록에서 그 사진 선택 → ④ 기존 AI 추론(runInspect) 그대로
// 촬영 서버는 Windows에서 win_camera.py --usb --serve 로 켠다 (Django·DB 변경 없음)
const cameraBtn = document.getElementById("camera_btn");
const cameraMsg = document.getElementById("camera_msg");
const CAMERA_URL = "http://127.0.0.1:18090";                  // win_camera.py SERVE_PORT와 같게

async function shootAndInspect() {
  cameraBtn.disabled = true;
  const clickAt = performance.now();
  try {
    // ① 촬영 (사진 한 장 찍는 데 몇 초 걸릴 수 있음)
    cameraMsg.textContent = "카메라로 촬영하는 중…";
    let shot;
    try {
      shot = await fetch(`${CAMERA_URL}/shoot`, { method: "POST" });
    } catch (e) {
      cameraMsg.textContent = "촬영 서버에 연결할 수 없습니다. Windows에서 win_camera.py --usb --serve 를 켜 주세요";
      logJs("camera_error", { level: "ERROR", error_code: "CAMERA_SERVER_DOWN", duration_ms: msSince(clickAt) });
      return;
    }
    if (!shot.ok) {
      const err = await shot.json().catch(() => ({}));
      cameraMsg.textContent = err.error || "촬영에 실패했습니다";
      logJs("camera_error", { level: "ERROR", http: shot.status, error_code: "SHOOT_FAILED", duration_ms: msSince(clickAt) });
      return;
    }
    const fileName = shot.headers.get("X-Sent-File") || `camera_${Date.now()}.jpg`;   // 촬영시각_ID앞8자리.jpg
    const photo = new File([await shot.blob()], fileName, { type: "image/jpeg" });
    logJs("camera_shot", { file: fileName, bytes: photo.size, duration_ms: msSince(clickAt) });

    // ② 기존 업로드 API로 저장 (폴더 이름은 업로드와 구분해 camera)
    cameraMsg.textContent = `업로드하는 중… ${fileName}`;
    const fd = new FormData();
    fd.append("folder_name", "camera");
    fd.append("images", photo);
    const res = await fetch("/inspector/images/", {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
      body: fd,
    });
    const data = await res.json();
    if (!res.ok) {
      cameraMsg.textContent = data.error.message;
      return;
    }
    if (data.count === 0) {                                   // 같은 이름이 이미 있음 (거의 없음)
      cameraMsg.textContent = "이미 올린 사진입니다. 다시 촬영해 주세요";
      return;
    }

    // ③ 목록 마지막 페이지에서 방금 올린 사진 선택 (업로드 버튼과 같은 방식)
    imgSearch.value = "";
    searchWord = "";
    await loadImageList("last");
    const newId = data.images[0].id;
    const i = shownImages.findIndex((img) => img.id === newId);
    const li = i >= 0 ? imgList.children[i] : imgList.lastElementChild;
    if (!li) {
      cameraMsg.textContent = "목록에서 사진을 찾지 못했습니다";
      return;
    }
    li.click();

    // ④ 기존 AI 추론 그대로 (결과·신호등은 같은 job_id)
    cameraMsg.textContent = `촬영 사진: ${fileName}`;
    await runInspect();
  } catch (e) {
    cameraMsg.textContent = "서버에 연결할 수 없습니다";
  } finally {
    cameraBtn.disabled = false;
  }
}
cameraBtn.addEventListener("click", shootAndInspect);


// ---------- U-8 상태 줄 · 화면 로그 (12/16 비동기) ----------
// 상태 문구: PENDING = 큐에서 차례 기다림, RUNNING = worker가 검사 중
const WAIT_TEXT = {
  PENDING: { big: "검사 순서를 기다리는 중", small: "대기열", kind: "pending" },
  RUNNING: { big: "이물검사 진행 중…", small: "처리 중", kind: "info" },
};

const msSince = (start) => Math.round((performance.now() - start) * 10) / 10;   // 밀리초, 소수 한 자리
const secondsSince = (start) => Math.floor((performance.now() - start) / 1000);

// 화면 로그 한 줄 (로그구조 1절 형식, 브라우저 콘솔에만). 토큰·쿠키는 넣지 않는다
function logJs(event, { level = "INFO", ...fields }) {
  const kst = new Date(Date.now() + 9 * 3600 * 1000).toISOString().replace("Z", "+09:00");
  console.log(JSON.stringify({ timestamp: kst, level, component: "js", event, ...fields }));
}

// 큰 글씨 한 줄 + (있으면) 작은 설명 한 줄
function setResult(big, sub = "", cls = "") {
  resultText.className = cls;
  resultText.textContent = big;
  if (sub) {
    const span = document.createElement("span");
    span.className = "sub";
    span.textContent = sub;
    resultText.appendChild(span);
  }
}

function showJobState(text, kind) {                           // 판정 결과 아래 작은 배지
  jobState.className = `badge ${kind}`;
  jobState.textContent = text;
  jobState.hidden = false;
}

function hideJobState() {
  jobState.hidden = true;
  jobState.textContent = "";
}

function showWaiting(status, sec) {                           // ① 대기 / ② 처리 중
  const t = WAIT_TEXT[status] || WAIT_TEXT.PENDING;
  setResult(t.big);
  showJobState(`${t.small} · ${sec}초째`, t.kind);
}

function showLate(status) {                                   // ⑥ 60초 초과: 실패가 아니라 아직 처리 중
  const t = WAIT_TEXT[status] || WAIT_TEXT.PENDING;
  setResult("처리가 늦어지고 있어요", "결과가 나오면 저장돼요", "late");
  showJobState(`${t.small} · 60초 넘음`, "unknown");
  recheckBtn.hidden = false;
}

// 4-2 inspect_status를 1초마다 불러 검사가 끝나기를 기다린다 (12/16 비동기 전환)
// done: 끝남(SUCCESS·FAILED) / timeout: 60번 물어봐도 아직 PENDING·RUNNING / error: 조회가 3번 연속 실패
// 60초를 넘겨도 서버는 계속 돌고 결과는 DB에 남는다
async function waitForResult(jobId, onWait, tries = 60, waitMs = 1000) {
  let polls = 0;
  let fails = 0;
  let last = "PENDING";
  for (let i = 0; i < tries; i++) {
    await new Promise((r) => setTimeout(r, waitMs));
    polls++;
    try {
      const res = await fetch(`/inspector/inspect/${jobId}/`);
      if (res.status === 401 || res.status === 403 || res.status === 404) {
        return { kind: "error", polls, last };               // 로그인 만료·남의 job → 다시 물어도 같음
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      fails = 0;
      if (data.status === "PENDING" || data.status === "RUNNING") {
        last = data.status;
        onWait(last);
        continue;
      }
      return { kind: "done", data, polls };
    } catch (e) {
      fails++;                                                // 네트워크가 잠깐 끊긴 것일 수 있음 (12/16)
      if (fails >= 3) return { kind: "error", polls, last };
    }
  }
  return { kind: "timeout", polls, last };
}

// 접수된 검사 1건을 끝까지 따라간다 (AI 추론 버튼, 결과 다시 확인 버튼이 같이 씀)
async function followJob(job) {
  const isShown = () => job.img.id === selectedImageId;       // 그 사이 다른 이미지를 골랐으면 화면은 그대로 (12/15)
  openJobs.set(job.img.id, job);
  recheckBtn.hidden = true;

  const r = await waitForResult(job.jobId, (status) => {
    job.lastStatus = status;
    if (isShown()) showWaiting(status, secondsSince(job.acceptedAt));
  });

  if (r.kind !== "done") {                                    // ⑥ 아직 안 끝남 → 실패로 표시하지 않음
    job.late = true;
    job.lastStatus = r.last;
    logJs("poll_timeout", { level: "WARNING", job_id: job.jobId, status: r.last, polls: r.polls,
                            duration_ms: msSince(job.clickAt) });
    if (isShown()) showLate(r.last);
    return;
  }

  openJobs.delete(job.img.id);
  const data = r.data;
  logJs("poll_done", { job_id: job.jobId, status: data.status, polls: r.polls, duration_ms: msSince(job.acceptedAt) });

  if (data.status === "FAILED") {                             // ④ 실패는 실패로. 판정(NG)으로 바꾸지 않음
    if (isShown()) {
      setResult("검사 실패", data.error.message);
      showJobState("판정은 저장되지 않았어요", "pending");
      logJs("rendered", { job_id: job.jobId, status: "FAILED", duration_ms: msSince(job.clickAt) });
    }
    return;
  }

  job.img.decision = data.decision;                           // 목록이 기억하는 판정도 바꿈 (12/15)
  if (job.li && job.li.isConnected) setBadge(job.li.querySelector(".badge"), data.decision);
  if (isShown()) {                                            // ③ 완료
    resultText.className = "";
    showResult(data);
    showJobState(`걸린 시간 ${(msSince(job.clickAt) / 1000).toFixed(1)}초`, "pending");
    logJs("rendered", { job_id: job.jobId, status: "SUCCESS", duration_ms: msSince(job.clickAt) });
  }
}

// ---------- U-2 AI 추론 (API-04) → U-8, U-7, U-11, U-4 ----------
async function runInspect() {
  if (!selectedImageId) {
    resultText.textContent = "검사할 이미지를 선택하세요";
    return;
  }
  const img = selectedImg;                                     // 검사하는 동안 다른 이미지를 골라도 헷갈리지 않게 (12/15)
  const li = selectedLi;                                      // (12/15)
  const clickAt = performance.now();                          // 화면 로그: 클릭 시각 (12/16)
  aiBtn.disabled = true;
  recheckBtn.hidden = true;
  hideJobState();
  setResult("이물검사 진행 중…");
  try {
    const res = await fetch("/inspector/inspect/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ image_id: img.id, request_id: crypto.randomUUID() }),   // 버튼 누른 순간의 이미지 (12/15)
    });
    const data = await res.json();

    if (!res.ok) {                                            // ⑤ 503 접수 실패 등
      logJs("inspect_error", { level: "ERROR", http: res.status, error_code: data.error?.code,
                               duration_ms: msSince(clickAt) });
      if (img.id !== selectedImageId) return;                 // 그 사이 다른 이미지를 골랐으면 문구를 덮지 않음 (12/15)
      if (res.status >= 502) {                                // 서버 문제는 NG가 아니라 검사 실패
        setResult("검사 실패", data.error.message);
        showJobState(data.error.code === "QUEUE_UNAVAILABLE" ? "접수되지 않았어요" : "판정은 저장되지 않았어요",
                     "pending");
      } else {
        setResult(data.error.message);
      }
      return;
    }

    if (res.status === 202) {                                 // 접수만 된 상태 → 결과를 따라간다 (12/16)
      const acceptedAt = performance.now();
      logJs("inspect_accepted", { job_id: data.job_id, http: 202, duration_ms: msSince(clickAt) });
      if (img.id === selectedImageId) showWaiting("PENDING", 0);
      await followJob({ jobId: data.job_id, img, li, clickAt, acceptedAt, lastStatus: "PENDING", late: false });
      return;
    }

    // 200 = 이미 검사한 이미지 → 저장된 결과
    img.decision = data.decision;
    setBadge(li.querySelector(".badge"), data.decision);
    if (img.id === selectedImageId) showResult(data);
  } catch (e) {
    logJs("inspect_error", { level: "ERROR", http: 0, error_code: "NETWORK", duration_ms: msSince(clickAt) });
    if (img.id === selectedImageId) setResult("검사 실패", "서버에 연결할 수 없습니다");
  } finally {
    aiBtn.disabled = false;
  }
}
aiBtn.addEventListener("click", runInspect);

// ⑥ 결과 다시 확인: 같은 job_id로 다시 조회만 한다. 새 검사를 만들지 않음 (12/16)
async function recheckResult() {
  const job = openJobs.get(selectedImageId);
  if (!job) return;
  job.late = false;
  aiBtn.disabled = true;
  recheckBtn.disabled = true;
  showWaiting(job.lastStatus, secondsSince(job.acceptedAt));
  try {
    await followJob(job);
  } finally {
    aiBtn.disabled = false;
    recheckBtn.disabled = false;
  }
}
recheckBtn.addEventListener("click", recheckResult);

function showResult(data) {
  showDecision(data.decision);                                // U-8
  showClassList(data.class_list, data.detections);            // U-7 (12/15 기준 미달 줄도 같이)
  classAll.textContent = data.class_all.message;              // U-11 (12/15 서버가 기준 미달 개수까지 문구로 줌)
  drawBoxes(data.detections);                                 // U-4
}

function addClassRow(text, countText, below) {
  const li = document.createElement("li");
  if (below) li.className = "below";                          // 기준 미달 줄은 회색 (12/15)
  const name = document.createElement("span");
  name.textContent = text;
  const count = document.createElement("b");
  count.textContent = countText;
  li.append(name, count);
  classList.appendChild(li);
}

// U-7: 기준을 넘은 클래스(흰색) + 기준 미달 클래스(회색, 12/15). 둘 다 없으면 "검출된 클래스 없음"
function showClassList(items, detections) {
  classList.textContent = "";
  items.forEach((c) => addClassRow(`${c.class_id} ${c.label}`, `${c.count}개`, false));

  const below = {};                                           // 기준 미달을 클래스별로 세기
  detections.filter((d) => !d.is_valid).forEach((d) => {
    const key = `${d.class_id} ${d.label}`;
    below[key] = (below[key] || 0) + 1;
  });
  Object.keys(below).sort().forEach((key) => addClassRow(key, `기준 미달 ${below[key]}개`, true));

  if (classList.children.length === 0) addClassRow("검출된 클래스 없음", "", false);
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