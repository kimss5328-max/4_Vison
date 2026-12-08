// SCR-001 사용자 페이지 — STEP 02: 파일 연결 확인만. 이벤트는 STEP 03에서 추가
console.log("inspector.js 로드됨");
fetch("/accounts/login/", {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value}, body: JSON.stringify({username: "worker01", password: "5678"})}).then(r => r.json()).then(console.log)