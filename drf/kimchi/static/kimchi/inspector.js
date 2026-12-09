// SCR-001 사용자 페이지
console.log("inspector.js 로드됨");
//fetch("/accounts/login/", {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value}, body: JSON.stringify({username: "worker01", password: "5678"})}).then(r => r.json()).then(console.log)
//fetch("/accounts/logout/", {method: "POST", headers: {"X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value}}).then(r => r.json()).then(console.log)

// 3-1. U-2 AI 추론 버튼 → U-8 판정 결과 문구 바꾸기 (API 없이) → 4-2에서 실제 서버 연결
// const aiBtn = document.getElementById("ai_btn");
// const resultText = document.getElementById("result_text");

// aiBtn.addEventListener("click", () => {
//   resultText.textContent = "버튼 연결 성공";
// });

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

// 12-2. U-9 폴더 업로드 (API-02) → 끝나면 목록 다시 불러오고 첫 이미지 고르기
async function uploadImages() {
  const files = folderOpen.files;
  if (files.length === 0) {
    uploadMsg.textContent = "고른 파일이 없습니다";
    return;
  }
  const folderName = files[0].webkitRelativePath.split("/")[0] || "upload";   // "폴더이름/파일.jpg" → "폴더이름"

  const fd = new FormData();
  fd.append("folder_name", folderName);
  for (const f of files) {
    fd.append("images", f);
  }

  uploadMsg.textContent = `이미지 ${files.length}장을 업로드하는 중…`;
  try {
    const res = await fetch("/inspector/images/", {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },        // form-data는 Content-Type을 직접 넣지 않음
      body: fd,
    });
    const data = await res.json();
    if (!res.ok) {
      uploadMsg.textContent = data.error.message;
      return;
    }
    uploadMsg.textContent = `이미지 ${data.count}장을 저장했습니다`;
    await loadImageList();                               // 목록 다시 불러오기
    const lastLi = imgList.lastElementChild;            // 방금 올린 것 중 마지막 줄을 골라 둠
    if (lastLi) lastLi.click();
  } catch (e) {
    uploadMsg.textContent = "서버에 연결할 수 없습니다";
  } finally {
    folderOpen.value = "";                               // 같은 폴더를 다시 골라도 change가 일어나게
  }
}

folderOpen.addEventListener("change", uploadImages);


// 12-3. 검사 결과 표시: U-8 판정, U-11 종합, U-7 클래스 목록, U-4 박스, 목록 글자 갱신
const classList = document.getElementById("class_list");
const aiImg = document.getElementById("ai_img");
let selectedLi = null;

function showResult(data) {
  resultText.textContent = `검사 완료: ${data.decision}`;
  classAll.textContent = data.class_all.message;
  showClassList(data.class_list);
  drawBoxes(data.detections);
  if (selectedLi) {
    selectedLi.textContent = selectedLi.textContent.replace(/— .*$/, `— ${data.decision}`);
  }
}

function showClassList(items) {
  classList.textContent = "";
  items.forEach((c) => {
    const li = document.createElement("li");
    li.textContent = `${c.class_id} ${c.label}: ${c.count}개`;
    classList.appendChild(li);
  });
}

function drawBoxes(detections) {
  const img = new Image();
  img.onload = () => {
    aiImg.width = img.naturalWidth;                 // canvas를 원본 크기로 → box 좌표를 그대로 씀
    aiImg.height = img.naturalHeight;
    const ctx = aiImg.getContext("2d");
    ctx.drawImage(img, 0, 0);
    ctx.lineWidth = Math.max(3, img.naturalWidth / 400);
    ctx.font = `${Math.max(20, img.naturalWidth / 60)}px sans-serif`;
    detections.forEach((d) => {
      const [x1, y1, x2, y2] = d.box;
      ctx.strokeStyle = d.is_valid ? "red" : "gray";
      ctx.setLineDash(d.is_valid ? [] : [10, 6]);   // 기준 미만은 점선
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.fillStyle = ctx.strokeStyle;
      ctx.fillText(`${d.label} ${d.confidence.toFixed(2)}`, x1, Math.max(y1 - 6, 20));
    });
  };
  img.src = mainImg.src;                             // 지금 고른 사진을 다시 불러와서 그 위에 그림
}

// 3-4. U-10 관리자 페이지 버튼 → /dashboard/로 이동 (관리자에게만 보임, 서버가 다시 권한 확인)
const adminBtn = document.getElementById("admin_btn");

function goDashboard() {
  window.location.href = "/dashboard/";
}

adminBtn.addEventListener("click", goDashboard);


// 4-2. U-2 AI 추론 버튼 → API-04 검사 (서버 연결)
const aiBtn = document.getElementById("ai_btn");
const resultText = document.getElementById("result_text");
const classAll = document.getElementById("class_all");
let selectedImageId = null;   // 검사할 이미지 id. 지금은 Console에서 넣음 (목록에서 고르기는 TODO 12)

function getCsrfToken() {
  return document.querySelector("[name=csrfmiddlewaretoken]").value;
}

async function runInspect() {
  if (!selectedImageId) {
    resultText.textContent = "검사할 이미지를 선택하세요";
    return;
  }
  aiBtn.disabled = true;                          // 검사 중에는 다시 못 누르게
  resultText.textContent = "이물검사 진행 중…";
  try {
    const res = await fetch("/inspector/inspect/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ image_id: selectedImageId, request_id: crypto.randomUUID() }),
    });
    const data = await res.json();
    if (!res.ok) {
      // 502·503·504는 AI 서버 문제 → NG가 아니라 "검사 실패"
      const prefix = res.status >= 502 ? "검사 실패: " : "";
      resultText.textContent = prefix + data.error.message;
      return;
    }
    showResult(data);
  } catch (e) {
    resultText.textContent = "검사 실패: 서버에 연결할 수 없습니다";
  } finally {
    aiBtn.disabled = false;                       // 성공이든 실패든 버튼 다시 켜기
  }
}

aiBtn.addEventListener("click", runInspect);


// 12-1. U-5 이미지 목록 (API-03) → 고르면 U-1 main_img에 표시하고 검사 대상으로
const imgList = document.getElementById("img_list");
const mainImg = document.getElementById("main_img");
const userBox = document.getElementById("user_box");

async function loadImageList() {
  try {
    const res = await fetch("/inspector/images/");          // GET이라 CSRF 필요 없음
    const data = await res.json();
    if (!res.ok) return;                                    // 401 등이면 목록을 그리지 않음

    imgList.textContent = "";                               // 예전 목록 지우기
    if (data.count === 0) {
      const li = document.createElement("li");
      li.textContent = "저장된 이미지가 없습니다";
      imgList.appendChild(li);
      return;
    }
    data.images.forEach((img) => {
      const li = document.createElement("li");
      li.textContent = `${img.original_name} — ${img.decision ?? "검사 전"}`;
      li.addEventListener("click", () => selectImage(img, li));
      imgList.appendChild(li);
    });
  } catch (e) {
    imgList.textContent = "목록을 불러오지 못했습니다";
  }
}

function selectImage(img, li) {
  selectedLi = li;                                          // ← 추가 (검사 뒤 이 줄 글자를 바꾸려고)
  selectedImageId = img.id;                                 // AI 추론 버튼이 이 id를 씀
  mainImg.src = img.file_path;                              // /media/... 주소
  resultText.textContent = img.decision ? `검사 완료: ${img.decision}` : "검사 대기";
  imgList.querySelectorAll("li").forEach((x) => x.classList.remove("selected"));
  li.classList.add("selected");                             // 고른 줄 표시 (CSS는 아래)
}

// 로그인한 상태(user_box가 보일 때)만 페이지 열 때 목록 불러오기
if (!userBox.hidden) {
  loadImageList();
}