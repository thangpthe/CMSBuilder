# CMSBuilder

CMSBuilder là hệ thống quản lý nội dung (Content Management System – CMS), hỗ trợ người dùng tạo, biên tập, quản lý và xuất bản các trang nội dung đa phương tiện thông qua Page Builder.

---

## 1. Tính năng

### Tài khoản và phân quyền

- Đăng ký, đăng nhập bằng username hoặc email.
- Xác thực bằng JWT Bearer Token.
- Lấy thông tin tài khoản hiện tại và đăng xuất/thu hồi token.
- Hỗ trợ vai trò `system_admin` và `page_admin`.
- Backend kiểm tra quyền truy cập và quyền sở hữu tài nguyên.

### Quản lý trang và Page Builder

- Tạo, xem danh sách, xem chi tiết, cập nhật và xóa trang.
- Quản lý tiêu đề, mô tả, slug và trạng thái xuất bản.
- Tạo, cập nhật, xóa và sắp xếp các khối nội dung.
- Hỗ trợ block văn bản, hình ảnh và video.
- Đồng bộ danh sách block thông qua API bulk sync.

### Media và xuất bản

- Upload hình ảnh JPG/JPEG/PNG, giới hạn 5 MB.
- Kiểm tra phần mở rộng, MIME type và nội dung thực tế của ảnh.
- Xem trước bản nháp theo quyền sở hữu.
- Publish/Unpublish trang.
- Liệt kê các trang đã xuất bản và truy cập trang công khai theo slug.

---

## 2. Công nghệ

| Thành phần        | Công nghệ                    |
| ----------------- | ---------------------------- |
| Frontend          | React 18, TypeScript, Vite 5 |
| Routing           | React Router DOM 6           |
| HTTP Client       | Axios                        |
| Icons             | Lucide React, React Icons    |
| Backend           | Python, FastAPI, Uvicorn     |
| Validation        | Pydantic 2                   |
| ORM               | SQLAlchemy 2                 |
| Migration         | Alembic                      |
| Database          | PostgreSQL                   |
| PostgreSQL driver | Psycopg 3                    |
| Authentication    | PyJWT                        |
| Password hashing  | pwdlib + Argon2              |
| Image processing  | Pillow                       |
| Upload            | python-multipart             |
| Environment       | python-dotenv                |

### Yêu cầu môi trường

- Git
- Node.js và npm
- Python 3.12
- PostgreSQL hoặc PostgreSQL managed database (nhóm hiện sử dụng Neon PostgreSQL)
- IDE khuyến nghị: Visual Studio Code

Kiểm tra cài đặt:

```bash
git --version
node --version
npm --version
python --version
```

---

## 3. Cấu trúc repository

```text
CMSBuilder/
├── backend/
│   ├── alembic/
│   │   └── versions/          # Database migrations
│   ├── app/
│   │   ├── core/              # Config, JWT, security
│   │   ├── db/                # SQLAlchemy engine/session
│   │   ├── models/            # ORM models
│   │   ├── routers/           # API endpoints
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Business logic
│   │   └── main.py            # FastAPI application
│   ├── scripts/
│   ├── uploads/images/        # Local image storage
│   ├── .env.example
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── contexts/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── styles/
│   │   └── utils/
│   ├── package.json
│   └── package-lock.json
└── README.md
```

Đây là sơ đồ các thư mục chính; các thư mục con có thể thay đổi trong quá trình phát triển.

---

## 4. Cài đặt và chạy local

Nên mở hai Terminal riêng: một chạy Backend, một chạy Frontend.

### 4.1. Clone repository

Lấy nhánh tích hợp `develop`:

```bash
git clone --branch develop https://github.com/thangpthe/CMSBuilder.git
cd CMSBuilder
```

Nếu cần làm việc trên nhánh khác, thay `develop` bằng tên nhánh tương ứng.

### 4.2. Cài đặt Backend

```bash
cd backend
```

Tạo virtual environment:

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS/Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Cài dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Tạo file cấu hình:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS/Linux**

```bash
cp .env.example .env
```

Cấu hình `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://DB_USER:DB_PASSWORD@DB_HOST:5432/DB_NAME?sslmode=require
JWT_SECRET_KEY=REPLACE_WITH_A_LONG_RANDOM_SECRET
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
```

| Biến                              | Ý nghĩa                                                  |
| --------------------------------- | -------------------------------------------------------- |
| `DATABASE_URL`                    | Chuỗi kết nối PostgreSQL                                 |
| `JWT_SECRET_KEY`                  | Khóa bí mật ký JWT; thay bằng giá trị ngẫu nhiên đủ mạnh |
| `JWT_ALGORITHM`                   | Thuật toán ký JWT, hiện dùng `HS256`                     |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Thời hạn access token, tính bằng phút                    |

**Bảo mật:** Không commit `.env`, không chia sẻ connection string hoặc JWT secret. Không sử dụng giá trị mẫu trong môi trường triển khai thật.

### 4.3. Chạy database migration

Đảm bảo `DATABASE_URL` trỏ đúng database, sau đó chạy từ thư mục `backend`:

```bash
alembic upgrade head
```

Kiểm tra revision và trạng thái model:

```bash
alembic current
alembic check
```

Khi thay đổi ORM model, cần tạo và review migration tương ứng. Không sửa schema database dùng chung một cách thủ công nếu chưa thống nhất với nhóm.

### 4.4. Khởi động Backend

Từ thư mục `backend`:

```bash
python -m uvicorn app.main:app --reload
```

Các địa chỉ mặc định:

| Dịch vụ      | URL                            |
| ------------ | ------------------------------ |
| API          | `http://127.0.0.1:8000`        |
| Swagger UI   | `http://127.0.0.1:8000/docs`   |
| ReDoc        | `http://127.0.0.1:8000/redoc`  |
| Health check | `http://127.0.0.1:8000/health` |

### 4.5. Cài đặt và chạy Frontend

Mở Terminal thứ hai tại thư mục gốc:

```bash
cd frontend
npm ci
```

Tạo `frontend/.env`:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Khởi động Vite:

```bash
npm run dev
```

Mở địa chỉ được hiển thị trong Terminal, mặc định thường là `http://localhost:5173`.

Sau khi thay đổi `.env`, cần khởi động lại Vite.

### 4.6. Kiểm tra và build Frontend

Các script được khai báo trong `frontend/package.json`:

```bash
npm run lint
npm run build
npm run preview
```

- `lint`: kiểm tra TypeScript cho cấu hình ứng dụng và cấu hình Vite.
- `build`: kiểm tra TypeScript và tạo bản build production.
- `preview`: chạy thử bản build production.
- Thư mục build: `frontend/dist/`.

---

## 5. API tổng quan

Xem schema và thử API tại `http://127.0.0.1:8000/docs`.

| Nhóm         | Method | Endpoint                                 | Mô tả                                        |
| ------------ | ------ | ---------------------------------------- | -------------------------------------------- |
| Health       | GET    | `/health`                                | Kiểm tra API                                 |
| Auth         | POST   | `/api/auth/register`                     | Đăng ký                                      |
| Auth         | POST   | `/api/auth/login`                        | Đăng nhập, nhận JWT                          |
| Auth         | GET    | `/api/auth/me`                           | Thông tin người dùng hiện tại                |
| Auth         | POST   | `/api/auth/logout`                       | Đăng xuất/thu hồi token                      |
| Users        | GET    | `/api/users`                             | Danh sách người dùng; yêu cầu `system_admin` |
| Pages        | POST   | `/api/pages`                             | Tạo trang                                    |
| Pages        | GET    | `/api/pages`                             | Danh sách trang của người dùng               |
| Pages        | GET    | `/api/pages/{page_id}`                   | Chi tiết trang và blocks                     |
| Pages        | PUT    | `/api/pages/{page_id}`                   | Cập nhật trang                               |
| Pages        | DELETE | `/api/pages/{page_id}`                   | Xóa trang                                    |
| Pages        | POST   | `/api/pages/{page_id}/publish`           | Xuất bản                                     |
| Pages        | POST   | `/api/pages/{page_id}/unpublish`         | Gỡ xuất bản                                  |
| Blocks       | POST   | `/api/pages/{page_id}/blocks`            | Tạo block                                    |
| Blocks       | GET    | `/api/pages/{page_id}/blocks`            | Danh sách blocks                             |
| Blocks       | PUT    | `/api/pages/{page_id}/blocks/reorder`    | Sắp xếp blocks                               |
| Blocks       | PUT    | `/api/pages/{page_id}/blocks/sync`       | Đồng bộ blocks                               |
| Blocks       | PUT    | `/api/pages/{page_id}/blocks/{block_id}` | Cập nhật block                               |
| Blocks       | DELETE | `/api/pages/{page_id}/blocks/{block_id}` | Xóa block                                    |
| Media        | POST   | `/api/media/upload`                      | Upload hình ảnh                              |
| Media        | GET    | `/api/media`                             | Danh sách media của user                     |
| Media        | GET    | `/api/media/{media_id}`                  | Chi tiết media                               |
| Public Pages | GET    | `/api/public/pages`                      | Danh sách trang đã xuất bản                  |
| Public Pages | GET    | `/api/public/pages/{slug}`               | Trang công khai theo slug                    |

Các API yêu cầu xác thực nhận token qua header:

```http
Authorization: Bearer <access_token>
```

Phân quyền phải được thực thi ở Backend; việc ẩn nút hoặc màn hình ở Frontend không thay thế kiểm tra quyền truy cập.

---

## 6. Database và migration

Các bảng nghiệp vụ chính:

| Bảng             | Chức năng                                |
| ---------------- | ---------------------------------------- |
| `users`          | Tài khoản, thông tin xác thực và vai trò |
| `pages`          | Trang do người dùng tạo                  |
| `content_blocks` | Các khối nội dung thuộc trang            |
| `media`          | Metadata hình ảnh tải lên                |
| `revoked_tokens` | JWT đã bị thu hồi                        |

Lệnh Alembic:

```bash
alembic current
alembic history
alembic upgrade head
alembic check
```

Quy trình thay đổi database:

1. Cập nhật ORM model.
2. Tạo migration.
3. Review nội dung migration.
4. Chạy migration trên database phát triển.
5. Kiểm tra schema và chức năng liên quan.
6. Commit model và migration cùng nhau.

Không xóa database hoặc sửa lịch sử migration để xử lý lỗi khi chưa xác định nguyên nhân.

---

## 7. Lưu trữ hình ảnh

Trong source hiện tại, ảnh được lưu cục bộ tại:

```text
backend/uploads/images/
```

Metadata được lưu trong bảng `media`; block hình ảnh tham chiếu đến bản ghi media tương ứng.

**Lưu ý triển khai:** filesystem của một số nền tảng hosting có thể là ephemeral, tức tệp có thể mất khi restart, redeploy hoặc thay instance. Vì vậy, không nên dùng thư mục local làm nơi lưu ảnh bền vững cho production. Cần tích hợp object/image storage như Cloudinary hoặc Amazon S3 trước khi triển khai lâu dài.

**Cloudinary/S3 chưa được tích hợp trong source được mô tả tại README này.**

---

## 8. Git workflow

Repository: https://github.com/thangpthe/CMSBuilder

| Branch      | Mục đích                |
| ----------- | ----------------------- |
| `main`      | Phiên bản ổn định       |
| `develop`   | Nhánh tích hợp của nhóm |
| `feature/*` | Phát triển tính năng    |
| `fix/*`     | Sửa lỗi                 |

Branch thành viên đã được nhóm quy ước:

| Thành viên | Branch          |
| ---------- | --------------- |
| Thăng      | `feature/thang` |
| Đạt        | `feature/dat`   |
| Vũ         | `feature/vu`    |
| Thủy       | `feature/thuy`  |

### Quy trình làm việc

1. Cập nhật `develop`.
2. Chuyển sang branch cá nhân/branch task.
3. Thực hiện task và kiểm tra.
4. Commit, push lên branch cá nhân.
5. Tạo Pull Request vào `develop`.
6. Team Leader/reviewer review và quyết định merge.

Ví dụ cập nhật branch cá nhân từ `develop`:

```bash
git fetch origin
git switch feature/dat
git status
git merge origin/develop
```

Chỉ merge khi working tree sạch hoặc thay đổi đang làm đã được lưu an toàn.

Ví dụ commit và push:

```bash
git add .
git commit -m "feat: add page preview"
git push origin feature/dat
```

Quy ước commit:

| Prefix      | Ý nghĩa                       |
| ----------- | ----------------------------- |
| `feat:`     | Thêm tính năng                |
| `fix:`      | Sửa lỗi                       |
| `docs:`     | Cập nhật tài liệu             |
| `refactor:` | Tái cấu trúc                  |
| `test:`     | Bổ sung/cập nhật kiểm thử     |
| `style:`    | Chỉnh sửa giao diện/định dạng |
| `chore:`    | Cấu hình, bảo trì             |

Nguyên tắc:

- Không phát triển trực tiếp trên `main`.
- Không tự ý push/merge vào `develop` nếu chưa được phân quyền.
- Không commit `.env`, secret, mật khẩu hoặc dữ liệu cá nhân.
- Không force push, sửa lịch sử hoặc xóa branch của người khác khi chưa thống nhất.
- Pull Request cần nêu phạm vi thay đổi, cách kiểm tra và ảnh minh họa nếu có thay đổi UI.
- Không báo kiểm thử đạt nếu chưa thực sự chạy kiểm thử.

---

## 9. Checklist trước khi tạo Pull Request

### Frontend

- [ ] `npm ci` cài dependencies thành công.
- [ ] `npm run lint` thành công.
- [ ] `npm run build` thành công.
- [ ] Các màn hình liên quan hoạt động đúng.
- [ ] Không có lỗi nghiêm trọng trong Browser Console.
- [ ] Frontend gọi đúng Backend URL.

### Backend

- [ ] Cài đặt dependencies thành công.
- [ ] Backend khởi động được.
- [ ] `/health` trả về trạng thái hoạt động.
- [ ] Kết nối đúng PostgreSQL.
- [ ] Alembic revision hợp lệ.
- [ ] Kiểm tra model/migration khi task có thay đổi database.
- [ ] API kiểm tra dữ liệu đầu vào, quyền sở hữu và quyền truy cập.
- [ ] Không trả thông tin nhạy cảm trong response/log.

### Tích hợp nghiệp vụ

- [ ] Đăng ký và đăng nhập.
- [ ] Tạo và cập nhật trang.
- [ ] Thêm, sửa, xóa, sắp xếp block.
- [ ] Upload và hiển thị hình ảnh.
- [ ] Lưu trang, tải lại và xác nhận dữ liệu được khôi phục.
- [ ] Xem trước bản nháp đúng quyền sở hữu.
- [ ] Publish và truy cập trang công khai.
- [ ] Unpublish và xác nhận trang không còn truy cập công khai.
- [ ] Tài khoản không có quyền không thể truy cập tài nguyên của người dùng khác.

---

## 10. Triển khai

Có thể triển khai các thành phần thành những dịch vụ riêng:

- **Backend:** hosting hỗ trợ Python/FastAPI.
- **Frontend:** static hosting hỗ trợ Vite build.
- **Database:** PostgreSQL managed service, ví dụ Neon.

### Backend

Lệnh chạy production tham khảo:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Các biến môi trường cần cấu hình:

```env
DATABASE_URL=...
JWT_SECRET_KEY=...
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ORIGINS=https://your-frontend-domain.example
```

`CORS_ORIGINS` là danh sách origin Frontend được phép gọi Backend; nhiều origin phân tách bằng dấu phẩy.

### Frontend

Build command:

```bash
npm ci && npm run build
```

Output directory:

```text
dist
```

Biến môi trường build:

```env
VITE_API_URL=https://your-backend-domain.example
```

Thay domain ví dụ bằng domain thực tế. Không đưa secret Backend vào biến `VITE_*` vì các giá trị này có thể được đọc từ trình duyệt.

### Lưu ý

- Dùng HTTPS cho môi trường deploy.
- Cấu hình CORS theo domain Frontend thực tế.
- Dùng secret riêng cho môi trường deploy.
- Kiểm tra kết nối PostgreSQL từ hosting.
- Thiết lập lưu trữ ảnh bền vững trước khi phụ thuộc vào ảnh upload.
- Kiểm thử lại đăng nhập, phân quyền, Page Builder, preview và publish sau deploy.

---

## 11. Xử lý sự cố

### Frontend không gọi được Backend

- Kiểm tra Backend đã chạy chưa.
- Kiểm tra `VITE_API_URL`.
- Kiểm tra `CORS_ORIGINS`.
- Kiểm tra endpoint và port.
- Khởi động lại Vite sau khi thay đổi `.env`.

### Backend không kết nối PostgreSQL

- Kiểm tra `DATABASE_URL`.
- Kiểm tra database và thông tin xác thực.
- Kiểm tra SSL/network policy của nhà cung cấp.
- Đảm bảo `psycopg` đã được cài.

Không chia sẻ connection string công khai vì có thể chứa thông tin xác thực.

### API trả về 401

- Kiểm tra header Bearer Token.
- Kiểm tra token còn hạn hay đã bị thu hồi.
- Đăng nhập lại nếu token không còn hợp lệ.

### API trả về 403

Tài khoản đã xác thực nhưng không có quyền thực hiện thao tác. Kiểm tra role và quyền sở hữu tài nguyên; không bỏ kiểm tra quyền ở Backend để né lỗi.

### Ảnh không hiển thị sau deploy

Kiểm tra URL ảnh, thư mục `backend/uploads/images/` và chính sách filesystem của hosting. Nếu filesystem là ephemeral, chuyển sang object/image storage bền vững.

### Alembic lỗi hoặc schema không đồng bộ

```bash
alembic current
alembic history
alembic check
```

Đối chiếu revision database với các migration trong repository trước khi thay đổi dữ liệu.

---

## 12. Tài liệu tham khảo

- Repository: https://github.com/thangpthe/CMSBuilder
- FastAPI: https://fastapi.tiangolo.com/
- React: https://react.dev/
- Vite: https://vite.dev/
- SQLAlchemy: https://docs.sqlalchemy.org/
- Alembic: https://alembic.sqlalchemy.org/
- PostgreSQL: https://www.postgresql.org/
- Neon: https://neon.tech/

---

## 13. Khởi động nhanh

Sau khi đã cấu hình `backend/.env` và `frontend/.env`, mở hai Terminal.

**Terminal 1 – Backend (Windows PowerShell):**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m uvicorn app.main:app --reload
```

**Terminal 2 – Frontend:**

```powershell
cd frontend
npm ci
npm run dev
```

Mở URL Frontend do Vite hiển thị. Tài liệu API:

```text
http://127.0.0.1:8000/docs
```

---

**CMSBuilder – Team Development Project**
