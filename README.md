# Campus Lost & Found System

[Báo cáo cuối kỳ của Nhóm 21](docs/Nhom21_Final_Report.pdf)

Hệ thống giúp sinh viên đăng tin đồ bị mất hoặc đồ nhặt được trong khuôn viên, rồi xử lý yêu cầu nhận lại đồ.

Đồ án SOA gồm ba dịch vụ nghiệp vụ. Mỗi dịch vụ quản lý một cơ sở dữ liệu SQLite riêng và gọi các dịch vụ khác qua REST.

## Chạy nhanh với Docker Compose

Trong thư mục chứa `docker-compose.yml`, chạy `docker compose up --build` rồi mở [bảng tin](http://127.0.0.1:8080). Khi chưa cấu hình SMTP, trang xác thực hiển thị mã OTP để thử nghiệm. Xem [kịch bản demo](#demo) để thử luồng nhận lại đồ với hai tài khoản.

## Tính năng

- Xác thực email bằng OTP 6 chữ số, hiệu lực 5 phút. Gửi lại mã sẽ vô hiệu hóa mã cũ. Tài khoản mới phải xác thực trước khi đăng nhập.
- Hai role: `USER` và `ADMIN`.
- Đăng tin `LOST` / `FOUND`, xem danh sách, lọc, sửa, xóa tin của mình.
- Gửi claim, xem claim của mình, chủ tin duyệt hoặc từ chối.
- Khi claim được approve, Claim Service gọi Item Service để chuyển tin sang `RESOLVED`.
- Nếu Item Service lỗi, claim không bị approve.
- Khi gặp lỗi truyền tải hoặc HTTP 5xx, client gọi tối đa 3 lần tính cả lần đầu, cách nhau 0,3 giây. Sau 3 lượt gọi liên tiếp đều hết số lần thử mà vẫn thất bại, client tạm ngừng gọi dịch vụ đó trong 15 giây. Trạng thái này lưu trong bộ nhớ từng tiến trình.

## Kiến trúc

[Sơ đồ kiến trúc](docs/so-do-ba-chuong-trinh.png)

```text
Browser
  |
  |  HTTP
  v
Frontend host (file tĩnh + proxy cùng origin)
  |
  +-- User Service   --> users.db
  +-- Item Service   --> items.db
  +-- Claim Service  --> claims.db
```

Frontend host không phải service nghiệp vụ thứ tư. Nó chỉ phục vụ HTML/CSS/JS và chuyển `/proxy/user`, `/proxy/item`, `/proxy/claim` sang đúng service, để trình duyệt gọi một origin.

Ranh giới:

- User Service phát hành JWT. Không biết item hay claim.
- Item Service sở hữu tin. Không mở `users.db` hay `claims.db`.
- Claim Service sở hữu yêu cầu nhận đồ. `item_id` và `claimant_id` chỉ là số tham chiếu, không phải foreign key xuyên database.

Giao tiếp REST thật:

- Tạo tin: Item Service gọi `GET /users/{id}` của User Service để chắc user còn tồn tại.
- Tạo claim: Claim Service gọi User Service và `GET /items/{id}`.
- Approve: Claim Service gọi `PUT /items/{id}/resolve` với header `X-Service-Key`.
- Xóa tin: Item Service gọi `DELETE /claims/item/{item_id}` với `X-Service-Key` trước khi xóa tin. Nếu cuộc gọi thất bại, Item Service giữ lại tin.

Các thư mục `api`, `services` và `repositories` lần lượt chứa router, logic nghiệp vụ và các hàm truy vấn. Một số thao tác như lọc tin và cập nhật trạng thái sử dụng trực tiếp SQLAlchemy Session trong lớp dịch vụ.

## Tech stack

- Python 3.10 trở lên (Docker dùng Python 3.11), FastAPI, Pydantic, SQLAlchemy, SQLite
- JWT (`PyJWT`), hash mật khẩu PBKDF2-SHA256 (thư viện chuẩn)
- `httpx` cho lời gọi service-to-service
- Frontend: HTML, CSS, JavaScript thuần
- OpenAPI: `/docs` và `/redoc` trên từng service
- Docker Compose là cách đóng gói để chạy. Không phải service nghiệp vụ, không dùng chung database.

## Cấu trúc thư mục chính

```text
campus-lost-found/
  .env.example
  docker-compose.yml
  docs/so-do-ba-chuong-trinh.png
  run.sh
  stop.sh
  requirements.txt
  tests/test_flows.py          # kiểm tra cả luồng, cần bật service
  tests/test_units.py           # kiểm tra từng mảnh, không cần bật service
  frontend/Dockerfile
  services/user-service/Dockerfile
  services/item-service/Dockerfile
  services/claim-service/Dockerfile
  frontend/
    server.py                 # host tĩnh + proxy, không có nghiệp vụ
    index.html                # bảng tin
    login.html
    register.html
    verify.html               # nhập và gửi lại OTP
    create-item.html          # báo mất hoặc báo nhặt được
    item-detail.html
    claims.html               # yêu cầu của tôi
    manage.html               # chủ tin duyệt claim
    css/styles.css
    js/api.js                 # mọi lời gọi HTTP nằm ở đây
    js/common.js
    js/home.js
    js/auth.js
    js/create.js
    js/detail.js
    js/claims.js
    js/manage.js
  services/user-service/
    users.db                  # tạo lúc chạy
    app/main.py
    app/api/                  # router
    app/services/             # nghiệp vụ đăng ký / đăng nhập
    app/repositories/
    app/models/
    app/schemas/
    app/core/                 # config.py, security.py, mail.py
    app/db/
  services/item-service/
    items.db
    app/clients/              # user_client.py, claim_client.py, http_retry.py
  services/claim-service/
    claims.db
    app/clients/              # item_client.py, user_client.py, http_retry.py
```

## Database

Không có foreign key xuyên file SQLite.

User Service, bảng `users`:

| Cột | Ý nghĩa |
|---|---|
| id | khóa chính |
| username | duy nhất |
| email | duy nhất, lưu chữ thường |
| password_hash | PBKDF2, không lưu plain text |
| role | `USER` hoặc `ADMIN` |
| is_verified | đã xác thực email hay chưa |
| created_at | thời điểm tạo |

User Service lưu mã xác thực trong bảng `otp_codes` của cùng file `users.db`. Mỗi bản ghi gồm `id`, `user_id`, `code_hash` (SHA-256), `expires_at`, `used` và `created_at`.

Item Service, bảng `items`:

| Cột | Ý nghĩa |
|---|---|
| id | khóa chính |
| title, description, category, location | nội dung tin |
| type | `LOST` hoặc `FOUND` |
| event_date | ngày mất hoặc ngày nhặt được |
| status | `OPEN` hoặc `RESOLVED` |
| reporter_id | id user bên User Service, chỉ là số |
| version | khởi tạo bằng 1, tăng 1 khi chuyển từ `OPEN` sang `RESOLVED` |
| created_at, updated_at | thời điểm |

Claim Service, bảng `claims`:

| Cột | Ý nghĩa |
|---|---|
| id | khóa chính |
| item_id | id tin bên Item Service, chỉ là số |
| claimant_id | id user bên User Service, chỉ là số |
| message | lời nhắn |
| status | `PENDING`, `APPROVED`, `REJECTED` |
| created_at, updated_at | thời điểm |

`RESOLVED` không được user tự đặt bằng `PUT /items/{id}`. Chỉ endpoint nội bộ `/resolve` đổi được status đó.

## Port

| Thành phần | Port | Tài liệu |
|---|---|---|
| Frontend | 8080 | giao diện |
| User Service | 8001 | http://127.0.0.1:8001/docs |
| Item Service | 8002 | http://127.0.0.1:8002/docs |
| Claim Service | 8003 | http://127.0.0.1:8003/docs |

## Biến môi trường

Có giá trị mặc định để chạy trên máy local. Đổi chúng nếu nộp hoặc demo chung máy.

| Biến | Mặc định | Dùng ở |
|---|---|---|
| `JWT_SECRET` | `dev-campus-lost-found-change-me` | cả 3 service, cùng một secret để verify JWT |
| `JWT_EXPIRE_MINUTES` | `720` | User Service |
| `SERVICE_API_KEY` | `dev-service-key` | Item và Claim dùng chung cho thao tác xử lý tin và xóa yêu cầu |
| `USER_SERVICE_URL` | `http://127.0.0.1:8001` | Item, Claim, frontend |
| `ITEM_SERVICE_URL` | `http://127.0.0.1:8002` | Claim, frontend |
| `CLAIM_SERVICE_URL` | `http://127.0.0.1:8003` | Item, frontend |
| `USER_DB_PATH` | `services/user-service/users.db` | User |
| `ITEM_DB_PATH` | `services/item-service/items.db` | Item |
| `CLAIM_DB_PATH` | `services/claim-service/claims.db` | Claim |
| `ADMIN_USERNAME` | `admin` | seed lúc khởi động User Service |
| `ADMIN_EMAIL` | `admin@campus.edu` | seed |
| `ADMIN_PASSWORD` | `admin123` | chỉ dùng khi chưa có tài khoản mang tên `ADMIN_USERNAME` |
| `SMTP_HOST`, `SMTP_PORT` | `smtp.gmail.com`, `587` | máy chủ gửi thư qua STARTTLS |
| `SMTP_USER`, `SMTP_PASSWORD` | trống | tài khoản gửi và mật khẩu ứng dụng |
| `SMTP_FROM` | trống | địa chỉ gửi, mặc định dùng `SMTP_USER` |

Đăng ký mới luôn tạo tài khoản `USER`. Tài khoản quản trị tạo lúc khởi động đã được xác thực.

### Cấu hình OTP và email

- **Demo và kiểm thử** — Để trống `SMTP_USER` và `SMTP_PASSWORD`. API trả mã trong `demo_otp` và trang xác thực hiển thị mã. Chỉ dùng chế độ này trong môi trường thử nghiệm riêng.
- **Gửi email** — Sao chép `.env.example` thành `.env`, điền cả hai biến trên rồi khởi động lại dịch vụ. Với Gmail, dùng mật khẩu ứng dụng. Khi bật SMTP, `demo_otp` là `null`. Nếu gửi thư lỗi 503 sau khi đã tạo tài khoản, dùng chức năng gửi lại mã. Giữ `.env` trên máy cá nhân, loại khỏi Git và ZIP chia sẻ.
- **Cách nạp biến** — `run.sh` đọc `.env` theo cú pháp shell. Lệnh Uvicorn chạy riêng chỉ dùng biến đã có trong môi trường nếu không chỉ định thêm file cấu hình. Docker Compose dùng URL nội bộ và đường dẫn `/data` cho SQLite. File Compose hiện tại không chuyển tiếp `ADMIN_USERNAME`, `ADMIN_EMAIL` và `JWT_EXPIRE_MINUTES` từ `.env` vào User Service.

## Cài đặt khi chạy trực tiếp bằng Python

Chạy lệnh sau từ thư mục gốc trong môi trường ảo đã kích hoạt. Có thể bỏ qua bước này nếu chỉ chạy Docker.

```bash
python -m pip install -r requirements.txt
```

Mỗi service cũng có `requirements.txt` riêng nếu muốn cài từng cái.

## Chạy

Dùng shell có `sh`, `curl` và `python3` để khởi động cả hệ thống. Trên Windows có thể dùng Docker Desktop hoặc chạy các lệnh riêng bên dưới.

```bash
sh run.sh
```

Mở giao diện tại http://127.0.0.1:8080

Dừng process đã ghi trong `run/`:

```bash
sh stop.sh
```

Để chạy riêng, mở bốn terminal tại thư mục gốc và chạy mỗi lệnh trong một terminal.

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --app-dir services/user-service
python -m uvicorn app.main:app --host 0.0.0.0 --port 8002 --app-dir services/item-service
python -m uvicorn app.main:app --host 0.0.0.0 --port 8003 --app-dir services/claim-service
python -m uvicorn server:app --host 0.0.0.0 --port 8080 --app-dir frontend
```

Swagger của từng service vẫn mở được khi không bật frontend.

## Chạy bằng Docker

Cần Docker Desktop đang mở. Trong thư mục project:

```bash
docker compose up --build
```

Mở http://127.0.0.1:8080

Swagger vẫn ở cổng 8001, 8002, 8003.

Dừng:

```bash
docker compose down
```

`docker compose down -v` xóa luôn database trong volume.

Docker không gộp nghiệp vụ. Mỗi container là một service, volume riêng (`user-data`, `item-data`, `claim-data`). Claim Service gọi Item Service qua tên container `http://item-service:8002`, không mở file database của nhau. Frontend container chỉ proxy, không phải service thứ tư.

## API

### User Service

| Method | Path | Auth | Việc làm |
|---|---|---|---|
| POST | `/auth/register` | không | 201, tạo USER chưa xác thực và cấp OTP |
| POST | `/auth/verify-otp` | không | nhận `email` và `otp` dạng chuỗi 6 chữ số |
| POST | `/auth/resend-otp` | không | nhận `email`, cấp mã mới |
| POST | `/auth/login` | không | 200, trả JWT |
| GET | `/users/me` | có | hồ sơ của mình, có email |
| GET | `/users/{id}` | có | hồ sơ công khai, không có email |
| GET | `/health` | không | service sống |

### Item Service

| Method | Path | Auth | Việc làm |
|---|---|---|---|
| POST | `/items` | user | 201, `reporter_id` lấy từ token |
| GET | `/items` | không, trừ `mine=true` | lọc `type`, `category`, `status`, `location`, `keyword` |
| GET | `/items/{id}` | không | chi tiết |
| PUT | `/items/{id}` | chủ tin hoặc ADMIN | sửa nội dung, không đổi status |
| DELETE | `/items/{id}` | chủ tin hoặc ADMIN | 204 |
| PUT | `/items/{id}/resolve` | header `X-Service-Key` | nội bộ, chuyển `RESOLVED` |
| GET | `/health` | không | service sống |

### Claim Service

| Method | Path | Auth | Việc làm |
|---|---|---|---|
| POST | `/claims` | user | tạo claim `PENDING` |
| GET | `/claims/my` | user | claim của tôi |
| GET | `/claims/item/{item_id}` | chủ tin hoặc ADMIN | claim của một tin |
| DELETE | `/claims/item/{item_id}` | header `X-Service-Key` | xóa mọi claim của tin, trả 204 |
| GET | `/claims/{id}` | người claim, chủ tin, hoặc ADMIN | một claim |
| PUT | `/claims/{id}/approve` | chủ tin hoặc ADMIN | gọi Item Service trước khi commit APPROVED |
| PUT | `/claims/{id}/reject` | chủ tin hoặc ADMIN | reject, không đổi tin |
| GET | `/health` | không | service sống |

Mã hay gặp: 201, 200, 204, 400, 401, 403, 404, 409, 422, 500, 503.

Lỗi nghiệp vụ thường có dạng `{"detail":"..."}`. Với lỗi xác thực dữ liệu 422, `detail` có thể là danh sách lỗi theo trường.

## Luật nghiệp vụ

1. Chỉ user đăng nhập mới tạo được tin.
2. Chỉ chủ tin hoặc ADMIN sửa / xóa tin.
3. Chỉ tin `OPEN` mới được claim.
4. Chỉ mục duy nhất có điều kiện trên cặp `claimant_id` và `item_id` chặn yêu cầu trùng khi có claim `PENDING` hoặc `APPROVED`. Sau khi bị từ chối, người dùng có thể gửi lại nếu tin vẫn `OPEN`.
5. Một tin chỉ có tối đa một claim `APPROVED`.
6. Approve: kiểm tra quyền và trạng thái, gọi Item Service, chỉ commit claim sau khi Item Service trả thành công.
7. Item Service lỗi hoặc không phản hồi: rollback claim về `PENDING`, trả 503 hoặc lỗi tương ứng. Không báo approve thành công.
8. Reject không chuyển tin sang `RESOLVED`.
9. Không claim tin `RESOLVED`.
10. Không approve claim đã `REJECTED`.
11. Không reject claim đã `APPROVED`.
12. Chủ tin hoặc ADMIN mới được duyệt claim của tin đó.

`reporter_id` và `claimant_id` lấy từ JWT, không nhận từ body.

## Luồng approve

1. Claim Service kiểm tra claim đang `PENDING`.
2. Gọi `GET /items/{id}`. Tin phải `OPEN`. Người gọi phải là chủ tin hoặc ADMIN.
3. Kiểm tra chưa có claim `APPROVED` khác.
4. Gán status `APPROVED` trong transaction, chưa commit.
5. Gọi `PUT /items/{id}/resolve` kèm `X-Service-Key`.
6. Item Service cập nhật với điều kiện đúng ID và `status = OPEN`, đồng thời tăng `version`. Nếu tin đã được xử lý, API trả 409. Điều kiện này giúp chỉ một lần duyệt thành công khi nhiều người duyệt đồng thời.
7. Claim Service commit. Nếu bước 5 lỗi, rollback. Claim vẫn `PENDING`.

### Giới hạn nhất quán dữ liệu

Mỗi dịch vụ chỉ kiểm soát giao dịch trong cơ sở dữ liệu của mình. Nếu không gọi được Item Service ngay từ đầu, tin vẫn mở và claim vẫn chờ duyệt. Nếu Item Service đã commit nhưng phản hồi bị mất, lần gọi lại có thể nhận 409. Claim Service khi đó rollback cục bộ, để lại tin `RESOLVED` và claim `PENDING`. Tiến trình Claim Service dừng trước khi commit cũng có thể gây ra tình trạng này.

Hệ thống chưa có giao dịch phân tán, thao tác bù trừ tự động hoặc tác vụ đối soát. Khi gặp tình huống trên, cần kiểm tra trạng thái ở cả hai dịch vụ.

## Demo

Tài khoản seed: `admin` / `admin123`.

1. Đăng ký tài khoản A, xác thực OTP, đăng nhập rồi đăng tin `FOUND`.
2. Đăng xuất. Đăng ký tài khoản B bằng email khác, xác thực OTP rồi đăng nhập B.
3. B thấy tin trên bảng tin, mở chi tiết, gửi claim.
4. Đăng xuất. Đăng nhập lại A.
5. Vào Duyệt yêu cầu, bấm Chấp nhận.
6. Claim Service gọi Item Service. Tin chuyển `Đã xử lý`.
7. B vào Yêu cầu của tôi, thấy đã chấp nhận. Gửi claim mới cho tin đó sẽ bị từ chối vì tin đã `RESOLVED`.

Trong Swagger, gọi `POST /auth/login` sau khi xác thực rồi sao chép giá trị `access_token`. Ở từng dịch vụ cần dùng, mở **Authorize** và chỉ dán chuỗi JWT. Swagger tự thêm tiền tố `Bearer`. Khi gọi HTTP trực tiếp, gửi header `Authorization: Bearer <token>`. Hai API nội bộ dùng `X-Service-Key`.

## Test

Cài các thư viện trong `requirements.txt` ở máy chạy test. Chạy từ thư mục gốc.

1. Chạy `python tests/test_units.py` để kiểm tra từng thành phần độc lập.
2. Dùng dữ liệu thử nghiệm vì bộ test tạo tài khoản, tin và yêu cầu. Để trống thông tin đăng nhập SMTP và khởi động lại ba backend. Có thể dùng `sh run.sh` hoặc `docker compose up --build`.
3. Chạy `python tests/test_flows.py` trong terminal khác. Script đọc `demo_otp` từ API nên sẽ không xác thực được khi bật gửi email. Dùng cấu hình mẫu với tài khoản `admin`. Nếu đã đổi khóa hoặc mật khẩu quản trị, đặt các biến tương ứng trong terminal chạy test.

Bộ test tích hợp còn kiểm tra việc xóa claim theo tin, hai yêu cầu trùng gửi đồng thời và hai thao tác duyệt cùng một tin.

Script kiểm tra đăng ký, trùng email, đăng nhập đúng/sai, thiếu token, tạo LOST/FOUND, lọc, sửa tin của mình, chặn sửa tin người khác, xóa, claim, claim trùng, item không tồn tại, user giả, approve, reject, không approve claim đã reject, không reject claim đã approve, người lạ không được duyệt, approve làm item `RESOLVED`, claim tin đã resolved, admin reject được claim của người khác.

Nó cũng kiểm tra hai việc không cần hạ Item Service:

- client gọi một port đóng và nhận 503
- approve bị lỗi giữa chừng thì claim vẫn `PENDING`

## Hạn chế

- Secret mặc định chỉ dành cho bài tập trên máy local.
- Không có refresh token, OAuth, upload ảnh, thông báo, chat, tìm kiếm full-text.
- Khi xóa tin, nếu Claim Service đã xóa các yêu cầu nhưng Item Service không thể hoàn tất giao dịch, tin có thể còn tồn tại mà mất các yêu cầu cũ.
- Role trong JWT của Item Service và Claim Service đổi khi đăng nhập lại. User Service đọc role từ database của nó.
- Trạng thái giữa hai dịch vụ có thể lệch khi mất phản hồi hoặc tiến trình dừng giữa hai lần commit.
- Frontend host là tiện ích chạy demo, không nằm trong nghiệp vụ SOA. Container frontend trong Docker cũng vậy.

## Giải thích nhanh khi bị hỏi

- Vì sao không dùng chung một database? Mỗi service sở hữu dữ liệu của nó. Claim chỉ giữ `item_id`, rồi hỏi Item Service khi cần.
- JWT do ai ký? User Service ký bằng `JWT_SECRET`. Hai service kia chỉ verify chữ ký, không mở `users.db`.
- Ai được đổi trạng thái thành `RESOLVED`? Trong luồng duyệt, Claim Service gọi API nội bộ bằng `X-Service-Key`. Item Service kiểm tra khóa này. API sửa nội dung không cho đổi trạng thái.
- Nếu mất kết nối lúc duyệt thì sao? Claim Service có thể rollback giao dịch của mình. Trạng thái tin phụ thuộc vào việc Item Service đã commit hay chưa.
- Frontend có đụng database không? Không. Mọi thứ đi qua `frontend/js/api.js`.
