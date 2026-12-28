const filters = document.getElementById("filters");
const list = document.getElementById("list");
const alertBox = document.getElementById("alert");

function queryFromForm() {
  const data = new FormData(filters);
  const params = new URLSearchParams();
  for (const [key, value] of data.entries()) {
    if (String(value).trim()) params.set(key, String(value).trim());
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

function card(item) {
  const me = api.currentUser();
  const mine = me && me.id === item.reporter_id ? `<span class="badge open">Của bạn</span>` : "";
  return `
    <article class="card ${badgeClass(item.type)}">
      <div class="badges">
        <span class="badge ${badgeClass(item.type)}">${escapeHtml(TYPE_LABEL[item.type] || item.type)}</span>
        <span class="badge ${badgeClass(item.status)}">${escapeHtml(STATUS_LABEL[item.status] || item.status)}</span>
        ${mine}
      </div>
      <a class="title" href="/item-detail.html?id=${item.id}">${escapeHtml(item.title)}</a>
      <p class="meta">${escapeHtml(categoryLabel(item.category))} · ${escapeHtml(item.location)} · ${formatDate(item.event_date)}</p>
      <p class="quiet">${escapeHtml(item.description)}</p>
    </article>`;
}

async function loadItems() {
  list.innerHTML = `<p class="empty">Đang tải bảng tin...</p>`;
  try {
    const items = await api.listItems(queryFromForm());
    if (!items.length) {
      list.innerHTML = `<p class="empty">Chưa có tin nào khớp bộ lọc.</p>`;
      return;
    }
    list.innerHTML = items.map(card).join("");
  } catch (error) {
    list.innerHTML = "";
    showAlert(alertBox, error.message);
  }
}

filters.addEventListener("submit", (event) => {
  event.preventDefault();
  showAlert(alertBox, "");
  loadItems();
});

document.getElementById("mine-btn").addEventListener("click", () => {
  if (!api.getToken()) {
    location.href = "/login.html?next=" + encodeURIComponent("/index.html");
    return;
  }
  const params = new URLSearchParams(new FormData(filters));
  params.set("mine", "true");
  list.innerHTML = `<p class="empty">Đang tải tin của bạn...</p>`;
  api.listItems(`?${params.toString()}`)
    .then((items) => {
      showAlert(alertBox, "");
      list.innerHTML = items.length
        ? items.map(card).join("")
        : `<p class="empty">Bạn chưa đăng tin nào.</p>`;
    })
    .catch((error) => showAlert(alertBox, error.message));
});

renderNav();
refreshMe().then(() => {
  renderNav();
  loadItems();
});
