# So sánh SecretGuard, Gitleaks và TruffleHog trên repository hoàn chỉnh

## Mục tiêu và phạm vi

Thí nghiệm bổ sung nhằm so sánh vận hành trên repository đầy đủ, giữ cấu trúc file thay vì tách mỗi dòng dữ liệu thành một file riêng như benchmark CredData. Ba repository công khai được quét tại commit cố định:

| Repository | Commit | File / dòng trong snapshot |
| --- | --- | ---: |
| `psf/requests` | `76dfda3dbbe33933fa68700320ad889a3b97aa6a` | 66 / 15.245 |
| `expressjs/express` | `43fca52d28a422c8be48fd489cbd4f2d6152bab6` | 165 / 27.032 |
| `gin-gonic/gin` | `eb4d4b52e5a0cf794e915ac2a62f0b0e3c631fa8` | 120 / 29.291 |

Mỗi bản clone không có thay đổi tracked file. Với từng repository, benchmark tạo một snapshot chung từ các file Git-tracked đáp ứng quy tắc phần mở rộng, thư mục, tên file và giới hạn 1 MB của SecretGuard. Cả ba công cụ nhận cùng tập file. Các cấu hình/ignore riêng của scanner không được đưa vào snapshot. SecretGuard dùng mô hình `creddata_candidate_v3`, ngưỡng cảnh báo 0,5 và ngưỡng chặn 0,8; Gitleaks 8.30.1 bật redaction; TruffleHog 3.99.7 tắt xác minh credential qua API. Môi trường đo là Windows 11 build 26300, Python 3.14.0, 16 luồng logic. Mỗi công cụ có một lượt khởi động không tính và ba lượt đo; thời gian báo cáo là trung vị, kèm khoảng min–max.

## Kết quả vận hành

| Repository | SecretGuard: cảnh báo / chặn | Gitleaks: phát hiện | TruffleHog: phát hiện | Thời gian trung vị SecretGuard / Gitleaks / TruffleHog |
| --- | ---: | ---: | ---: | --- |
| `psf/requests` | 60 / 38 | 0 | 12 | 3,122 / 0,401 / 0,869 giây |
| `expressjs/express` | 74 / 49 | 0 | 0 | 4,476 / 0,361 / 0,860 giây |
| `gin-gonic/gin` | 75 / 25 | 3 | 0 | 4,141 / 0,395 / 0,881 giây |

Khoảng thời gian đo được:

| Công cụ | `requests` | `express` | `gin` |
| --- | ---: | ---: | ---: |
| SecretGuard | 3,118–3,199 s | 4,471–4,584 s | 4,118–4,224 s |
| Gitleaks | 0,391–0,417 s | 0,350–0,368 s | 0,389–0,410 s |
| TruffleHog | 0,859–0,880 s | 0,849–0,866 s | 0,865–0,887 s |

Số phát hiện của ba công cụ không cùng một ngưỡng ngữ nghĩa: SecretGuard có hai ngưỡng xác suất, trong khi hai công cụ đối chứng dùng bộ quy tắc/detector riêng. Vì vậy, các con số trên là số cảnh báo theo cấu hình đã nêu, không phải số secret thật.

## Diễn giải công bằng

Trong ba repository được chọn, Gitleaks có thời gian thấp nhất (0,361–0,401 giây) và phát ra ít cảnh báo nhất (0–3). TruffleHog mất 0,860–0,881 giây và phát hiện 12 kết quả ở `requests`. SecretGuard mất 3,122–4,476 giây, phát ra 60–75 cảnh báo và 25–49 cảnh báo ở ngưỡng chặn. Quan sát này cho thấy SecretGuard có độ trễ và khối lượng cần triage cao hơn trong phép đo này; nó không chứng minh SecretGuard phát hiện nhiều secret thật hơn, cũng không chứng minh cảnh báo của công cụ khác chính xác hơn.

Mặc dù đầu vào file đã được cân bằng và giữ cấu trúc repository, cách phát hiện không đồng nhất: SecretGuard chấm candidate theo từng dòng; Gitleaks và TruffleHog áp dụng detector, parser và cách gom kết quả riêng. Do đó, cùng danh sách file không làm cho ngữ nghĩa phát hiện trở nên tương đương. TruffleHog chạy không xác minh để tránh gọi dịch vụ/API, nên thí nghiệm không đánh giá khả năng giảm báo nhầm khi bật xác minh. Redaction của Gitleaks giúp tránh ghi giá trị credential vào báo cáo.

Không có ground truth độc lập được gán nhãn cho toàn bộ file của ba repository, kể cả vùng không bị cảnh báo. Vì thế không thể tính precision, recall, FPR hoặc F1 cho thí nghiệm này; cũng không thể dùng số cảnh báo hay overlap file để xếp hạng độ chính xác. Ba repository là các ví dụ vận hành, không phải mẫu đủ lớn để suy rộng cho mọi dự án.

## Đối chiếu với benchmark CredData có nhãn

Trên test CredData với mô hình production ban đầu tại ngưỡng chặn, SecretGuard có precision 87,84%, recall 48,34% và F1 62,36%; Gitleaks có precision 92,16%, recall 25,50% và F1 39,94%. Chênh lệch F1 của SecretGuard so với Gitleaks là +22,42 điểm phần trăm, nhưng khoảng tin cậy bootstrap ghép cặp theo repository 95% là [−11,69; +38,74], bao gồm 0. Do đó chưa đủ bằng chứng thống kê để kết luận SecretGuard vượt trội Gitleaks ở chế độ ngăn chặn. Đây cũng là benchmark dòng: mỗi dòng được chuyển thành file riêng, nên không tương đương hoàn toàn với quét repository nguyên trạng.

Kết quả CredData của `creddata_candidate_v3` là thăm dò vì các lỗi test ban đầu đã được dùng để định hướng sửa đổi; không dùng kết quả đó để khẳng định hiệu năng độc lập. Muốn kết luận chính xác hơn cần chọn trước nhiều repository độc lập, kiểm tra thủ công cả vùng được và không được cảnh báo để tạo ground truth, rồi tính các chỉ số cùng khoảng tin cậy ghép cặp theo repository.

## Ưu, nhược điểm theo bằng chứng hiện có

| Công cụ | Ưu điểm quan sát được | Hạn chế và lưu ý |
| --- | --- | --- |
| SecretGuard | Cho phép tách ngưỡng cảnh báo và chặn; trên CredData có recall cao hơn Gitleaks ở ngưỡng chặn, dù khác biệt F1 chưa có ý nghĩa thống kê rõ. | Chậm hơn trong phép đo full-repo; số cảnh báo cao tạo thêm công việc triage. Mô hình học từ CredData và chấm theo dòng nên có rủi ro lệch phân phối, đặc biệt với secret nhiều dòng. |
| Gitleaks | Nhanh nhất trong phép đo full-repo; trên CredData có precision cao và FPR thấp hơn SecretGuard production tại ngưỡng chặn. | Recall thấp hơn SecretGuard trên CredData; ít cảnh báo trên ba repository không chứng minh không có secret bị bỏ sót. |
| TruffleHog | Có detector theo loại credential/dịch vụ và hỗ trợ quy trình xác minh. | Xác minh bị tắt trong phép đo này, nên chưa đánh giá được lợi ích của verify; số cảnh báo phụ thuộc detector và cấu hình. |

Kết luận thận trọng là các công cụ có những đánh đổi khác nhau và có thể bổ sung cho nhau; dữ liệu hiện có không chứng minh một công cụ luôn vượt trội.

## Tái lập

Chạy từ thư mục `secret-detector`:

```powershell
python -m src.benchmark_full_repo --repo <clone> --model creddata_candidate_v3 --gitleaks <gitleaks.exe> --trufflehog <trufflehog.exe> --repeat 3
```

Chi tiết từng repository, gồm overlap theo file và thời gian từng lượt, được lưu trong `full_repo_requests.md`, `full_repo_express.md`, `full_repo_gin.md` và các file JSON cùng tên. Báo cáo không lưu giá trị secret.
