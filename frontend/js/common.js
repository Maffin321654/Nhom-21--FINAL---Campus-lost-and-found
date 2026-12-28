const TYPE_LABEL = { LOST: "Đồ bị mất", FOUND: "Đồ nhặt được" };
const STATUS_LABEL = { OPEN: "Đang mở", RESOLVED: "Đã xử lý" };
const CLAIM_LABEL = { PENDING: "Chờ duyệt", APPROVED: "Đã chấp nhận", REJECTED: "Từ chối" };
const CATEGORIES = [
  ["Electronics", "Điện tử"],
  ["Documents", "Giấy tờ"],
  ["Keys", "Chìa khóa"],
  ["Wallet", "Ví"],
  ["Clothing", "Quần áo"],
  ["Bag", "Túi / balo"],
  ["Books", "Sách"],
  ["ID Card", "Thẻ"],
  ["Other", "Khác"],
];

function escapeHtml(value) {
  const node = document.createElement("span");
  node.textContent = value == null ? "" : String(value);
  return node.innerHTML;
}

function categoryLabel(value) {
  const found = CATEGORIES.find(([key]) => key === value);
  return found ? found[1] : value;
}

function formatDate(value) {
  if (!value) return "";
  const day = String(value).slice(0, 10);
  const parts = day.split("-");
  if (parts.length !== 3) return escapeHtml(value);
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

function showAlert(element, message, kind) {
  if (!element) return;
  if (!message) {
    element.hidden = true;
    element.textContent = "";
    return;
  }
  element.hidden = false;
  element.textContent = message;
  element.className = `alert${kind ? ` ${kind}` : ""}`;
}

function renderNav() {
  const nav = document.getElementById("nav");
  if (!nav) return;
  const user = api.currentUser();
  const path = location.pathname;
  const links = [
    ["/index.html", "Bảng tin"],
    ["/create-item.html?type=LOST", "Báo mất"],
    ["/create-item.html?type=FOUND", "Báo nhặt được"],
    ["/claims.html", "Yêu cầu của tôi"],
    ["/manage.html", "Duyệt yêu cầu"],
  ];
  const html = links
    .map(([href, label]) => {
      const bare = href.split("?")[0];
      const active =
        path.endsWith(bare) || (bare === "/index.html" && (path === "/" || path === ""));
      return `<a class="${active ? "active" : ""}" href="${href}">${label}</a>`;
    })
    .join("");
  const account = user
    ? `<span class="who">${escapeHtml(user.username)}</span><button type="button" id="logout-btn">Đăng xuất</button>`
    : `<a href="/login.html">Đăng nhập</a><a class="nav-solid" href="/register.html">Đăng ký</a>`;
  nav.innerHTML = html + account;
  const logout = document.getElementById("logout-btn");
  if (logout) {
    logout.addEventListener("click", () => {
      api.logout();
      location.href = "/login.html";
    });
  }
}

function requireUser() {
  if (api.getToken() && api.currentUser()) return api.currentUser();
  const next = encodeURIComponent(location.pathname + location.search);
  location.href = `/login.html?next=${next}`;
  return null;
}

async function refreshMe() {
  if (!api.getToken()) return null;
  try {
    const me = await api.me();
    api.saveSession(api.getToken(), me);
    return me;
  } catch (error) {
    if (error.status === 401) api.logout();
    return null;
  }
}

function categoryOptions(selected) {
  return CATEGORIES.map(
    ([value, label]) =>
      `<option value="${value}"${value === selected ? " selected" : ""}>${label}</option>`
  ).join("");
}

function badgeClass(value) {
  return String(value || "").toLowerCase();
}
