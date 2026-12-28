const list = document.getElementById("list");
const alertBox = document.getElementById("alert");

function claimRow(claim) {
  const actions = claim.status === "PENDING"
    ? `<div class="row-actions">
        <button class="primary" type="button" data-approve="${claim.id}">Chấp nhận</button>
        <button class="danger" type="button" data-reject="${claim.id}">Từ chối</button>
      </div>`
    : "";
  return `
    <div class="claim">
      <div class="badges"><span class="badge ${badgeClass(claim.status)}">${escapeHtml(CLAIM_LABEL[claim.status] || claim.status)}</span></div>
      <p><strong>${escapeHtml(claim.claimant_name)}</strong> · ${formatDate(claim.created_at)}</p>
      <p>${escapeHtml(claim.message)}</p>
      ${actions}
    </div>`;
}

async function load() {
  if (!requireUser()) return;
  list.innerHTML = `<p class="empty">Đang tải tin của bạn...</p>`;
  try {
    const items = await api.listItems("?mine=true");
    if (!items.length) {
      list.innerHTML = `<p class="empty">Bạn chưa có tin nào để duyệt. Hãy đăng một tin đồ mất hoặc đồ nhặt được.</p>`;
      return;
    }
    const blocks = await Promise.all(
      items.map(async (item) => {
        let claims = [];
        try {
          claims = await api.itemClaims(item.id);
        } catch (error) {
          return `<article class="panel"><h2>${escapeHtml(item.title)}</h2><p class="alert">${escapeHtml(error.message)}</p></article>`;
        }
        const named = await Promise.all(
          claims.map(async (claim) => {
            try {
              const user = await api.user(claim.claimant_id);
              return { ...claim, claimant_name: user.username };
            } catch {
              return { ...claim, claimant_name: `Người dùng #${claim.claimant_id}` };
            }
          })
        );
        return `
          <article class="panel stack">
            <div class="badges">
              <span class="badge ${badgeClass(item.type)}">${escapeHtml(TYPE_LABEL[item.type] || item.type)}</span>
              <span class="badge ${badgeClass(item.status)}">${escapeHtml(STATUS_LABEL[item.status] || item.status)}</span>
            </div>
            <h2><a href="/item-detail.html?id=${item.id}">${escapeHtml(item.title)}</a></h2>
            ${named.length ? named.map(claimRow).join("") : `<p class="quiet">Chưa có yêu cầu.</p>`}
          </article>`;
      })
    );
    list.innerHTML = blocks.join("");
    list.querySelectorAll("[data-approve]").forEach((button) => {
      button.addEventListener("click", () => act(button, "approve"));
    });
    list.querySelectorAll("[data-reject]").forEach((button) => {
      button.addEventListener("click", () => act(button, "reject"));
    });
  } catch (error) {
    list.innerHTML = "";
    showAlert(alertBox, error.message);
  }
}

async function act(button, action) {
  button.disabled = true;
  try {
    if (action === "approve") await api.approveClaim(button.dataset.approve);
    else await api.rejectClaim(button.dataset.reject);
    showAlert(
      alertBox,
      action === "approve"
        ? "Đã chấp nhận. Item Service đã nhận lệnh RESOLVED từ Claim Service."
        : "Đã từ chối. Trạng thái tin không đổi.",
      "ok"
    );
    await load();
  } catch (error) {
    showAlert(alertBox, error.message);
    button.disabled = false;
  }
}

renderNav();
refreshMe().then(() => {
  renderNav();
  load();
});
