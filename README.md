# SecretGuard

SecretGuard là hệ thống phát hiện secret trong mã nguồn, tích hợp vào Git pre-commit hook và GitHub Actions. Python scanning engine trích xuất candidate, tính feature và chấm điểm bằng mô hình ML; backend Node.js lưu lịch sử quét vào SQL Server và cung cấp API cho dashboard React.

> **Phạm vi:** hệ thống phát hiện theo heuristic/ML, không xác minh secret còn hiệu lực và không thay thế quy trình quản lý secret. Hook có thể bị bỏ qua; để bắt buộc kiểm tra khi merge cần cấu hình branch protection trên GitHub.

## Mục lục

- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Kết quả đánh giá](#kết-quả-đánh-giá)
- [Công nghệ sử dụng](#công-nghệ-sử-dụng)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Cài đặt](#cài-đặt)
- [Cấu hình môi trường](#cấu-hình-môi-trường)
- [Chạy dự án](#chạy-dự-án)
- [CI/CD](#cicd)
- [Tái lập thực nghiệm](#tái-lập-thực-nghiệm)
- [Dữ liệu](#dữ-liệu)
- [Tính năng và hạn chế](#tính-năng-và-hạn-chế)
- [Tài liệu](#tài-liệu)

## Kiến trúc hệ thống

```bash
 Lập trình viên                      GitHub
      │ git commit                      │ push / pull request
      ▼                                 ▼
 Hook pre-commit               GitHub Actions: secret-scan ──(needs)──► deploy ──► EC2 (Nginx + PM2)
      │                                 │
      └──────────────┬──────────────────┘
                     ▼
   Scanning Engine (Python)
   dòng mã → trích candidate → 36 feature → XGBoost đã hiệu chỉnh → điểm của dòng
                     │
                     ├── điểm ≥ 0,8 ──► ⛔ CHẶN (mã thoát 1: hủy commit / làm job CI thất bại)
                     ├── điểm ≥ 0,5 ──► ⚠️ CẢNH BÁO
                     ▼
   POST /api/scans (header x-api-key) ──► Backend (Node.js + Express) ──► SQL Server
                                                  │
                                                  ▼ (JWT)
                                      Frontend (React): dashboard
```

**Nguyên tắc thiết kế.** Quyết định chặn luôn do Scanning Engine đưa ra tại chỗ, không phụ thuộc backend hay mạng. Backend chỉ ghi nhận lịch sử và phục vụ dashboard. Hook cục bộ có thể bị bỏ qua bằng `git commit --no-verify`, nên điểm chặn bắt buộc là bước `secret-scan` trong CI kết hợp branch protection.

## Kết quả đánh giá

Kết quả dưới đây lấy từ báo cáo **test** đã lưu trong repository, trên CredData ở mức dòng mã (7.438 dòng, 51 repository; 22,30% dòng mang nhãn secret). Ngưỡng cảnh báo là 0,5 và ngưỡng chặn là 0,8.

| Phương pháp | Precision | Recall | F1 | FPR |
| --- | --- :|---:|---:|---:|
| Regex | 87,20% | 17,24% | 28,79% | 0,73% |
| Gitleaks 8.30.1 | 92,16% | 25,50% | 39,94% | 0,62% |
| TruffleHog 3.99.7 (tắt xác minh) | 38,46% | 1,21% | 2,34% | 0,55% |
| **SecretGuard, cảnh báo (điểm ≥ 0,5)** | 82,30% | 64,20% | 72,13% | 3,96% |
| **SecretGuard, chặn (điểm ≥ 0,8)** | 87,84% | 48,34% | 62,36% | 1,92% |

Đây là kết quả trên tập test của CredData; tỷ lệ secret trong tập này không đại diện cho mọi repository. FPR cao hơn có thể dẫn đến nhiều cảnh báo giả khi áp dụng ở môi trường có tỷ lệ secret thấp. Các công cụ được chạy với cấu hình mặc định; TruffleHog dùng `--no-verification`, Gitleaks dùng `--redact`. Không nên diễn giải đây là so sánh toàn diện trên mọi loại secret/dữ liệu. Đây là kết quả production ban đầu; sau khi xem lỗi test và điều chỉnh candidate/training, model `creddata_candidate_v3` cũng được chạy trên cùng test với mục đích thăm dò. Kết quả sau điều chỉnh không còn là đánh giá độc lập; cần holdout mới để xác nhận phiên bản sau điều chỉnh.

Báo cáo chi tiết, khoảng tin cậy và giao thức đánh giá: [secret-detector/reports/production/evaluation_report.md](secret-detector/reports/production/evaluation_report.md), [secret-detector/reports/tool_benchmark.md](secret-detector/reports/tool_benchmark.md) và [EXPERIMENTS.md](EXPERIMENTS.md).

## Công nghệ sử dụng

|Thành phần|Công nghệ|
|---|---|
|Scanning Engine|Python; scikit-learn, XGBoost, pandas, joblib; regex và entropy Shannon|
|Backend API|Node.js + Express; gói `mssql`|
|Database|SQL Server|
|Frontend|React + Vite|
|Authentication|JWT (access token) + refresh token cho quản trị viên; API key riêng cho engine|
|CI/CD|GitHub Actions|
|Triển khai|AWS EC2 (Ubuntu), Nginx và PM2 (qua GitHub Actions; cần cấu hình máy chủ trước)|

## Cấu trúc thư mục

```bash
secret-guard/
├── .github/workflows/secret-scan.yml  quét CI và deploy phụ thuộc vào bước quét
├── backend/                           API Express và mã truy cập SQL Server
├── frontend/                          giao diện React + Vite
├── deploy/                            setup.sh và secret-security.conf
├── secret-detector/                   scanning engine Python
│   ├── main.py, requirements*.txt     CLI và dependencies
│   ├── models/                         mô hình production, model card và thí nghiệm
│   ├── reports/                        báo cáo đánh giá/benchmark đang có trong repo
│   ├── src/                            trích candidate, feature, train, evaluate
│   └── tests/                          kiểm thử Python
├── DATASET.md, EXPERIMENTS.md          tài liệu dữ liệu và thực nghiệm (ở thư mục gốc)
└── .gitignore

`.secretguardignore` là file tùy chọn do người dùng tạo ở thư mục gốc; file này không có sẵn trong repository.
```

## Cài đặt

### Yêu cầu hệ thống

- Python 3.14 (phiên bản đang dùng trong GitHub Actions; xem `secret-detector/requirements.txt` và model card)
- Node.js `^20.19.0` hoặc `>=22.12.0` và npm (theo yêu cầu của Vite trong lockfile; script triển khai cài Node.js 20.x)
- SQL Server (máy triển khai mẫu cài SQL Server 2022)
- Git

### 1. Clone repository

```bash
git clone https://github.com/CHOU-003/SecretGuard.git
cd SecretGuard
```

### 2. Scanning Engine

```bash
cd secret-detector
python -m venv venv
.\venv\Scripts\Activate.ps1    # Windows PowerShell
# Linux/macOS: source venv/bin/activate
python --version               # cần là Python 3.14
pip install -r requirements.txt
```

Lệnh tiếp theo chạy từ thư mục gốc repository (mở terminal mới hoặc chạy `cd ..` trước).

### 3. Backend

```bash
cd backend
npm install
```

### 4. Frontend

```bash
cd frontend
npm install
```

### 5. Cơ sở dữ liệu

Backend cần SQL Server, bật SQL authentication (Mixed Mode) và TCP/IP, cùng các bảng mà API sử dụng. **Repository hiện không có file `schema.sql`/migration và backend không tự tạo bảng khi khởi động**; cần chuẩn bị database với schema tương thích trước khi chạy backend. Không có đủ cơ sở để hướng dẫn chạy một lệnh SQL khởi tạo từ repository hiện tại.

## Cấu hình môi trường

Không commit các file `.env`. Dùng giá trị ngẫu nhiên riêng, **không dùng lại giá trị trong ví dụ**.

Tạo `backend/.env`:

```dotenv
DB_USER=secretguard_app
DB_PASSWORD=<mật khẩu SQL Server>
DB_SERVER=127.0.0.1
DB_NAME=SecretGuardDB
DB_PORT=1433

PORT=3000
JWT_ACCESS_SECRET=<chuỗi ngẫu nhiên>
JWT_REFRESH_SECRET=<chuỗi ngẫu nhiên khác>
JWT_ACCESS_EXPIRES=15m
JWT_REFRESH_EXPIRES_DAYS=7
SERVICE_API_KEY=<chuỗi ngẫu nhiên, dùng chung với engine>
FRONTEND_URL=http://localhost:5173

# Tùy chọn: gửi email khi scan bị chặn (cấu hình SMTP của nhà cung cấp email)
SMTP_HOST=<máy chủ SMTP>
SMTP_PORT=587
SMTP_USER=<tài khoản SMTP>
SMTP_PASS=<mật khẩu hoặc app password SMTP>
NOTIFY_EMAILS=<địa chỉ nhận thông báo>
```

Các biến SMTP/email là tùy chọn; backend gửi email cho scan `blocked` từ pre-commit/CI. Khởi động lại backend sau khi sửa `.env`. Tạo `secret-detector/.env` để engine gửi kết quả quét đến backend:

```dotenv
BACKEND_URL=http://localhost:3000
SERVICE_API_KEY=<cùng giá trị với backend>
```

Tạo chuỗi ngẫu nhiên: `python -c "import secrets; print(secrets.token_hex(32))"`.

Sau khi đã tạo database/schema và cấu hình `backend/.env`, tạo tài khoản quản trị một lần:

```bash
cd backend
node src/scripts/seedAdmin.js USERNAME PASSWORD
```

Thay `USERNAME` và `PASSWORD` bằng giá trị bạn chọn. Lệnh nhận mật khẩu qua tham số dòng lệnh; tránh dùng mật khẩu thật trong shell có lưu lịch sử.

## Chạy dự án

Mở hai terminal từ thư mục gốc repository.

### Backend

```bash
cd backend
npm start
```

### Frontend

```bash
cd frontend
npm run dev
```

### Cài Git hook pre-commit (chặn secret tại máy lập trình viên)

```bash
python secret-detector/src/install_hook.py
```

Hook nằm trong `.git/hooks` nên không được Git theo dõi; **mỗi máy chạy lệnh này một lần**. Hook gọi Python trong `secret-detector/venv` và hủy commit nếu engine trả mã khác 0. Gỡ hook: `python secret-detector/src/install_hook.py --uninstall`.

### Quét thủ công

```bash
# quét các file đã git add (như hook)
python secret-detector/main.py --path . --mode staged --no-report

# quét toàn bộ cây thư mục (như CI)
python secret-detector/main.py --path . --mode full --no-report
```

|Tham số|Ý nghĩa|
|---|---|
|`--warn-threshold`|Ngưỡng cảnh báo (mặc định 0,5)|
|`--threshold`|Ngưỡng chặn (mặc định 0,8)|
|`--no-report`|Không gửi kết quả về backend|
|`--model`|`production` (mặc định) hoặc tên thí nghiệm trong `models/experiments/`|

Mã thoát: `0` cho qua (kể cả chỉ có cảnh báo), `1` bị chặn hoặc engine gặp lỗi. Giá trị secret được che khi in; không xem nội dung console như nơi lưu trữ an toàn.

### Loại trừ có kiểm soát

- Thêm `# secretguard:ignore` vào cuối dòng cần bỏ qua.
- Hoặc liệt kê đường dẫn/mẫu glob trong `.secretguardignore` ở gốc repo (mỗi dòng một mục; `#` là chú thích; mục kết thúc bằng `/` loại cả thư mục).

Số dòng và số file bị loại luôn được in ra để việc lạm dụng không bị che giấu.

## CI/CD

Workflow `.github/workflows/secret-scan.yml`:

1. **`secret-scan`**: chạy ở mọi push và pull request vào `develop` và `main`; quét toàn repo (`--mode full`), thất bại khi có phát hiện vượt ngưỡng chặn.
2. **`deploy`**: `needs: secret-scan`, chỉ chạy khi push lên `main`; đồng bộ mã lên EC2, dựng frontend, khởi động lại backend bằng PM2.

Cần cấu hình trên GitHub cho deploy: secrets `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY`; tạo Environment tên `production`. Để CI ghi kết quả scan về backend, cấu hình thêm secret `SERVICE_API_KEY` và variable `BACKEND_URL` (không cấu hình thì job scan vẫn chạy, nhưng không gửi lịch sử về backend). Để chặn merge khi scan thất bại, cấu hình branch protection yêu cầu check `secret-scan` thành công. Workflow chạy với Python 3.14.

## Tái lập thực nghiệm

Chạy trong `secret-detector`, theo thứ tự. Dữ liệu CredData cần được tải/chuẩn bị riêng theo [DATASET.md](DATASET.md); dữ liệu không được lưu trong repository.

```bash
python -m src.build_dataset                                   # dữ liệu tổng hợp (chỉ để kiểm tra quy trình)
python -m src.import_external --creddata-dir <đường dẫn CredData>
python -m src.check_dataset                                   # kiểm tra overlap
python -m src.build_features
python -m src.train_ml --train-on creddata --tag creddata_v2
python -m src.evaluate --models creddata_v2 --split val --sources creddata    # chọn ngưỡng trên validation
python -m src.train_ml --promote creddata_v2
python -m src.measure_time                                    # thời gian xử lý
# đánh giá cuối trên test: mỗi lệnh chạy MỘT lần, sau khi đã chốt mô hình và ngưỡng
python -m src.evaluate --models production --sources creddata --threshold 0.8
python -m src.benchmark_tools --model production --sources creddata --gitleaks <gitleaks.exe> --trufflehog <trufflehog.exe> --warn-threshold 0.5 --threshold 0.8
```

Mỗi lần chạm tập test được ghi vào `reports/test_access_log.txt`. Seed cố định là 42; model card nằm cùng model ở `models/`.

## Dữ liệu

- **CredData** (Samsung, dữ liệu thật): các dòng mã nguồn nghi vấn từ các dự án mã nguồn mở, do người duyệt gán nhãn; giá trị credential đã được làm mờ. Dùng để huấn luyện và đánh giá. Chia theo repository.
- **Dữ liệu tổng hợp** do tác giả sinh: chỉ dùng để kiểm tra quy trình; mô hình học từ nó không áp dụng được cho dữ liệu thật.

Nguồn gốc, schema, thống kê, cách chia và kiểm tra overlap: [DATASET.md](DATASET.md). Dữ liệu CredData và dữ liệu trích xuất không được kèm trong repository; không dùng credential tìm thấy trong dữ liệu để gọi dịch vụ thật.

## Tính năng và hạn chế

### Đã hoàn thành

- [x] Scanning Engine: trích candidate, 36 feature, XGBoost đã hiệu chỉnh xác suất, điểm cấp dòng
- [x] Git hook pre-commit (đọc nội dung staged) và script cài đặt
- [x] Bước quét CI (`--mode full`), cổng chặn deploy (`needs`)
- [x] Backend ↔ SQL Server; API ghi nhận và truy vấn lịch sử quét; xác thực JWT (quản trị viên) và API key (engine)
- [x] Dashboard: tổng quan, thống kê, lịch sử và chi tiết lần quét
- [x] Quản lý project và xem audit log
- [x] Cơ chế loại trừ có kiểm soát, che giá trị secret khi in
- [x] Bộ công cụ dữ liệu, huấn luyện, đánh giá, so sánh với Gitleaks và TruffleHog, đo thời gian

### Chưa làm

- [ ] Cấu hình ngưỡng từ dashboard; duyệt hoặc đánh dấu báo nhầm
- [ ] Quét lịch sử commit

### Hạn chế đã biết

- Ở chế độ pre-commit, `commit_hash` ghi vào cơ sở dữ liệu là commit cha.
- Chưa xác minh khóa còn hiệu lực (cố ý, vì lý do an toàn).

## Tài liệu

- [DATASET.md](DATASET.md): nguồn gốc dữ liệu, schema, thống kê, kiểm tra overlap
- [EXPERIMENTS.md](EXPERIMENTS.md): giao thức, kết quả thực nghiệm, thời gian xử lý
- [secret-detector/reports/production/evaluation_report.md](secret-detector/reports/production/evaluation_report.md): báo cáo đánh giá production
- [secret-detector/reports/tool_benchmark.md](secret-detector/reports/tool_benchmark.md): so sánh với Gitleaks và TruffleHog

## Giấy phép

Repository chưa công bố giấy phép phần mềm. Dữ liệu CredData và các công cụ bên thứ ba (Gitleaks, TruffleHog) tuân theo giấy phép riêng của chúng.
