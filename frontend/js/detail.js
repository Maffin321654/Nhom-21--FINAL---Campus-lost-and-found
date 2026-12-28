const alertBox = document.getElementById("alert");
const content = document.getElementById("content");
const itemId = Number(new URLSearchParams(location.search).get("id"));

function claimBlock(claim, canModerate) {
  const actions = canModerate && claim.status === "PENDING"
    ? `<div class="row-actions">
        <button class="primary" type="button" data-approve="${claim.id}">Chấp nhận</button>
        <button class="danger" type="button" data-reject="${claim.id}">Từ chối</button>
      </div>`
    : "";
  return `
    <div class="claim">
      <div class="badges">
        <span class="badge ${badgeClass(claim.status)}">${escapeHtml(CLAIM_LABEL[claim.status] || claim.status)}</span>
      </div>
      <p><strong>${escapeHtml(claim.claimant_name || "Người dùng #" + claim.claimant_id)}</strong></p>
      <p>${escapeHtml(claim.message)}</p>
      <p class="quiet">${formatDate(claim.created_at)}</p>
      ${actions}
    </div>`;
}

async function withNames(claims) {
  const ids = [...new Set(claims.map((claim) => claim.claimant_id))];
  const names = {};
  await Promise.all(
    ids.map(async (id) => {
      try {
        const user = await api.user(id);
        names[id] = user.username;
      } catch {
        names[id] = `Người dùng #${id}`;
      }
    })
  );
  return claims.map((claim) => ({ ...claim, claimant_name: names[claim.claimant_id] }));
}

function render(item, me, claims) {
  const isOwner = me && (me.id === item.reporter_id || me.role === "ADMIN");
  const canClaim = me && item.status === "OPEN" && me.id !== item.reporter_id;
  const claimForm = !me
    ? `<p class="quiet">Đăng nhập để gửi yêu cầu nhận đồ.</p><a class="button primary" href="/login.html?next=${encodeURIComponent(location.pathname + location.search)}">Đăng nhập</a>`
    : canClaim
      ? `<form id="claim-form" class="stack">
          <div class="field"><label for="message">Lời nhắn cho người đăng</label>
          <textarea id="message" name="message" required minlength="5" maxlength="1000" placeholder="Mô tả đặc điểm chỉ bạn biết, hoặc nơi bạn có thể nhận đồ."></textarea></div>
          <button class="primary" type="submit">Gửi yêu cầu</button>
        </form>`
      : item.status !== "OPEN"
        ? `<p class="quiet">Tin này đã xử lý, không nhận yêu cầu mới.</p>`
        : `<p class="quiet">Bạn là người đăng tin này.</p>`;

  const claimsHtml = isOwner
    ? `<section class="panel stack">
        <h2>Yêu cầu nhận đồ</h2>
        ${claims.length ? claims.map((claim) => claimBlock(claim, true)).join("") : `<p class="quiet">Chưa có yêu cầu.</p>`}
      </section>`
    : "";

  content.innerHTML = `
    <div class="split">
      <article class="panel stack">
        <div class="badges">
          <span class="badge ${badgeClass(item.type)}">${escapeHtml(TYPE_LABEL[item.type] || item.type)}</span>
          <span class="badge ${badgeClass(item.status)}">${escapeHtml(STATUS_LABEL[item.status] || item.status)}</span>
        </div>
        <h1>${escapeHtml(item.title)}</h1>
        <p class="meta">${escapeHtml(categoryLabel(item.category))} · ${escapeHtml(item.location)} · ${formatDate(item.event_date)}</p>
        <p>${escapeHtml(item.description)}</p>
        ${isOwner ? `<details>
          <summary>Sửa tin</summary>
          <form id="edit-form" class="stack">
            <div class="field"><label>Tiêu đề</label><input name="title" required minlength="3" maxlength="120" value="${escapeHtml(item.title)}"></div>
            <div class="field"><label>Mô tả</label><textarea name="description" required minlength="5" maxlength="2000">${escapeHtml(item.description)}</textarea></div>
            <div class="field"><label>Danh mục</label><select name="category">${categoryOptions(item.category)}</select></div>
            <div class="field"><label>Địa điểm</label><input name="location" required minlength="2" maxlength="120" value="${escapeHtml(item.location)}"></div>
            <div class="field"><label>Ngày xảy ra</label><input name="event_date" type="date" required value="${escapeHtml(String(item.event_date).slice(0, 10))}"></div>
            <div class="row-actions">
              <button class="primary" type="submit">Lưu</button>
              <button class="danger" id="delete-btn" type="button">Xóa tin</button>
            </div>
          </form>
        </details>` : ""}
      </article>
      <aside class="panel stack">
        <h2>Nhận lại đồ</h2>
        ${claimForm}
      </aside>
    </div>
    ${claimsHtml}`;

  const claimFormEl = document.getElementById("claim-form");
  if (claimFormEl) {
    claimFormEl.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = claimFormEl.querySelector("button");
      button.disabled = true;
      try {
        await api.createClaim({ item_id: item.id, message: claimFormEl.message.value.trim() });
        showAlert(alertBox, "Đã gửi yêu cầu. Theo dõi ở mục Yêu cầu của tôi.", "ok");
        claimFormEl.reset();
      } catch (error) {
        showAlert(alertBox, error.message);
      } finally {
        button.disabled = false;
      }
    });
  }

  const editForm = document.getElementById("edit-form");
  if (editForm) {
    editForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        await api.updateItem(item.id, {
          title: editForm.title.value.trim(),
          description: editForm.description.value.trim(),
          category: editForm.category.value,
          location: editForm.location.value.trim(),
          event_date: editForm.event_date.value,
        });
        showAlert(alertBox, "Đã lưu thay đổi.", "ok");
        await load();
      } catch (error) {
        showAlert(alertBox, error.message);
      }
    });
    document.getElementById("delete-btn").addEventListener("click", async () => {
      if (!confirm("Xóa tin này?")) return;
      try {
        await api.deleteItem(item.id);
        location.href = "/index.html";
      } catch (error) {
        showAlert(alertBox, error.message);
      }
    });
  }

  content.querySelectorAll("[data-approve]").forEach((button) => {
    button.addEventListener("click", () => moderate(button.dataset.approve, "approve", button));
  });
  content.querySelectorAll("[data-reject]").forEach((button) => {
    button.addEventListener("click", () => moderate(button.dataset.reject, "reject", button));
  });
}

async function moderate(id, action, button) {
  button.disabled = true;
  try {
    if (action === "approve") await api.approveClaim(id);
    else await api.rejectClaim(id);
    showAlert(
      alertBox,
      action === "approve"
        ? "Đã chấp nhận. Claim Service đã gọi Item Service, tin chuyển sang đã xử lý."
        : "Đã từ chối yêu cầu. Tin không đổi trạng thái.",
      "ok"
    );
    await load();
  } catch (error) {
    showAlert(alertBox, error.message);
    button.disabled = false;
  }
}

async function load() {
  if (!itemId) {
    showAlert(alertBox, "Thiếu mã tin.");
    return;
  }
  try {
    const item = await api.getItem(itemId);
    const me = api.currentUser();
    let claims = [];
    if (me && (me.id === item.reporter_id || me.role === "ADMIN")) {
      claims = await withNames(await api.itemClaims(item.id));
    }
    render(item, me, claims);
  } catch (error) {
    content.innerHTML = "";
    showAlert(alertBox, error.message);
  }
}

renderNav();
refreshMe().then(() => {
  renderNav();
  load();
});
