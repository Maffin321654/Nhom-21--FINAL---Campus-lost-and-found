const form = document.getElementById("item-form");
const alertBox = document.getElementById("alert");
const typeInput = document.getElementById("item-type");
const heading = document.getElementById("page-title");
const lede = document.getElementById("page-lede");
const params = new URLSearchParams(location.search);
const type = params.get("type") === "FOUND" ? "FOUND" : "LOST";

typeInput.value = type;
heading.textContent = type === "FOUND" ? "Báo đồ nhặt được" : "Báo đồ bị mất";
lede.textContent =
  type === "FOUND"
    ? "Ghi lại món đồ bạn nhặt được. Người mất sẽ gửi yêu cầu nhận lại, bạn duyệt trên trang tin."
    : "Mô tả món đồ bạn đánh rơi. Khi có người nhặt được và bạn xác nhận, tin sẽ chuyển sang đã xử lý.";
document.getElementById("category").innerHTML = categoryOptions("Other");
document.getElementById("event-date").value = new Date().toISOString().slice(0, 10);

renderNav();
refreshMe().then((me) => {
  renderNav();
  if (!me) {
    location.href = `/login.html?next=${encodeURIComponent(location.pathname + location.search)}`;
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  showAlert(alertBox, "");
  const submit = form.querySelector("button[type=submit]");
  submit.disabled = true;
  const payload = {
    title: form.title.value.trim(),
    description: form.description.value.trim(),
    category: form.category.value,
    type,
    location: form.location.value.trim(),
    event_date: form.event_date.value,
  };
  try {
    const item = await api.createItem(payload);
    location.href = `/item-detail.html?id=${item.id}`;
  } catch (error) {
    showAlert(alertBox, error.message);
    submit.disabled = false;
  }
});
