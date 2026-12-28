/* One place for HTTP calls. Pages do not call fetch() themselves. */
const api = (() => {
  const BASE = {
    user: "/proxy/user",
    item: "/proxy/item",
    claim: "/proxy/claim",
  };
  const TOKEN_KEY = "lf_token";
  const USER_KEY = "lf_user";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function currentUser() {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  }

  function saveSession(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  async function request(base, path, { method = "GET", body, auth = true } = {}) {
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (auth && getToken()) headers.Authorization = `Bearer ${getToken()}`;
    let response;
    try {
      response = await fetch(base + path, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch {
      const error = new Error("Không kết nối được máy chủ.");
      error.status = 0;
      throw error;
    }
    if (response.status === 204) return null;
    const text = await response.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { detail: text };
      }
    }
    if (!response.ok) {
      const error = new Error(messageFrom(data, response.status));
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  function messageFrom(data, status) {
    const detail = data && data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => item.msg || item.message || "Dữ liệu không hợp lệ")
        .join(". ");
    }
    if (status === 401) return "Bạn cần đăng nhập.";
    return "Yêu cầu không thành công.";
  }

  return {
    getToken,
    currentUser,
    saveSession,
    logout,
    register: (payload) => request(BASE.user, "/auth/register", { method: "POST", body: payload, auth: false }),
    verifyOtp: (payload) => request(BASE.user, "/auth/verify-otp", { method: "POST", body: payload, auth: false }),
    resendOtp: (payload) => request(BASE.user, "/auth/resend-otp", { method: "POST", body: payload, auth: false }),
    login: (payload) => request(BASE.user, "/auth/login", { method: "POST", body: payload, auth: false }),
    me: () => request(BASE.user, "/users/me"),
    user: (id) => request(BASE.user, `/users/${id}`),
    listItems: (query) => request(BASE.item, `/items${query || ""}`, { auth: true }),
    getItem: (id) => request(BASE.item, `/items/${id}`, { auth: false }),
    createItem: (payload) => request(BASE.item, "/items", { method: "POST", body: payload }),
    updateItem: (id, payload) => request(BASE.item, `/items/${id}`, { method: "PUT", body: payload }),
    deleteItem: (id) => request(BASE.item, `/items/${id}`, { method: "DELETE" }),
    createClaim: (payload) => request(BASE.claim, "/claims", { method: "POST", body: payload }),
    myClaims: () => request(BASE.claim, "/claims/my"),
    itemClaims: (itemId) => request(BASE.claim, `/claims/item/${itemId}`),
    approveClaim: (id) => request(BASE.claim, `/claims/${id}/approve`, { method: "PUT" }),
    rejectClaim: (id) => request(BASE.claim, `/claims/${id}/reject`, { method: "PUT" }),
  };
})();
