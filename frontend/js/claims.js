const list = document.getElementById("list");
const alertBox = document.getElementById("alert");

renderNav();

async function load() {
  if (!requireUser()) return;
  list.innerHTML = `<p class="empty">Đang tải yêu cầu...</p>`;
  try {
    const claims = await api.myClaims();
    if (!claims.length) {
      list.innerHTML = `<p class="empty">Bạn chưa gửi yêu cầu nào.</p>`;
      return;
    }
    const cards = await Promise.all(
      claims.map(async (claim) => {
        let title = `Tin #${claim.item_id}`;
        let status = "";
        try {
          const item = await api.getItem(claim.item_id);
          title = item.title;
          status = item.status;
        } catch {
          title = `Tin #${claim.item_id} (không còn trên Item Service)`;
        }
        return `
          <article class="card">
            <div class="badges">
              <span class="badge ${badgeClass(claim.status)}">${escapeHtml(CLAIM_LABEL[claim.status] || claim.status)}</span>
              ${status ? `<span class="badge ${badgeClass(status)}">${escapeHtml(STATUS_LABEL[status] || status)}</span>` : ""}
            </div>
            <a class="title" href="/item-detail.html?id=${claim.item_id}">${escapeHtml(title)}</a>
            <p>${escapeHtml(claim.message)}</p>
            <p class="quiet">Gửi ngày ${formatDate(claim.created_at)}</p>
          </article>`;
      })
    );
    list.innerHTML = cards.join("");
  } catch (error) {
    list.innerHTML = "";
    showAlert(alertBox, error.message);
  }
}

refreshMe().then(() => {
  renderNav();
  load();
});
