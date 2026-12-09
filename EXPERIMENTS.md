# Thực nghiệm và kết quả

Số liệu **validation** và **test** đều được đo trên dữ liệu thật. Kết quả test ban đầu là của model production trước khi cải thiện candidate. Sau khi xem lỗi Password/PEM trên test, candidate và cách gán nhãn train đã được sửa; lần đánh giá `creddata_candidate_v3` trên cùng test vì vậy chỉ có tính thăm dò, không còn là bằng chứng độc lập. Muốn kết luận xác nhận cần một holdout mới. Thời gian xử lý (mục 10) đo trên một máy cá nhân, nên chỉ có giá trị tham khảo.

## 1. Giao thức đánh giá

- **Dữ liệu:** CredData, chia theo repository (234 repo train, 50 validation, 51 test). Xem [DATASET.md](DATASET.md).
- **Hai mức đo.** Mức *candidate* (mỗi chuỗi nghi vấn là một mẫu) dùng để chọn mô hình. Mức *dòng* (điểm của dòng là điểm cao nhất trong các candidate của dòng) mô tả đúng thứ người dùng thấy, và dùng để chọn ngưỡng. Một dòng secret mà bộ trích không sinh được candidate nào bị tính là bỏ sót.
- **Chọn mô hình và ngưỡng trên validation.** Ở lần đánh giá production ban đầu, test chỉ được chạm ở bước cuối. Mọi lần chạm đều ghi vào `reports/test_access_log.txt`; lần đánh giá model mới sau khi phân tích lỗi test được đánh dấu thăm dò ở mục 9.1.
- **Validation đã dùng cho nhiều vòng quyết định:** thiết kế feature, chọn mô hình, chọn ngưỡng. Test production ban đầu là kết quả độc lập tại thời điểm đó; sau khi xem lỗi test và sửa candidate/training, test không còn độc lập cho `creddata_candidate_v3`.
- **Độ bất định:** khoảng tin cậy Wilson cho recall và FPR; bootstrap theo repo (500 lần) cho AUC và cho chênh lệch F1.
- **Seed** cố định 42; mỗi mô hình có `model_card.json`.

## 2. Mô hình và feature (mức candidate, validation)

### Tác dụng của nhóm feature ngữ cảnh

| Chỉ số | 19 feature | 36 feature | Thay đổi |
| --- | --- | --- | --- |
| PR-AUC | 0,538 | 0,692 | +0,154 |
| ROC-AUC | 0,909 | 0,943 | +0,033 |
| Log loss | 0,2346 | 0,1915 | giảm 18% |
| ECE | 0,0609 | 0,0352 | giảm 42% |
| Precision / Recall / FPR tại 0,5 | 0,503 / 0,674 / 0,080 | 0,595 / 0,661 / 0,054 | precision tăng, recall giữ |

Cải thiện xuất hiện ở cả sáu biến thể mô hình (PR-AUC của Random Forest thô: 0,465 lên 0,638; của XGBoost thô: 0,502 lên 0,670), nên không phải do may mắn ở một mô hình. 13 feature mới mô tả tên khóa đứng ngay trước giá trị và hình dạng của giá trị.

### Sáu mô hình với 36 feature

| Mô hình | ROC-AUC | PR-AUC | Brier | Log loss | ECE |
| --- | --- | --- | --- | --- | --- |
| Random Forest (thô) | 0,9332 | 0,6382 | 0,0780 | 0,2589 | 0,1044 |
| Random Forest và sigmoid | 0,9284 | 0,6192 | 0,0695 | 0,2259 | 0,0365 |
| Random Forest và isotonic | 0,9289 | 0,6244 | 0,0676 | 0,2165 | 0,0432 |
| XGBoost (thô) | 0,9443 | 0,6701 | 0,0742 | 0,2618 | 0,0577 |
| XGBoost và sigmoid | 0,9428 | 0,6947 | 0,0629 | 0,2042 | 0,0376 |
| **XGBoost và isotonic (được chọn)** | 0,9425 | 0,6916 | 0,0608 | **0,1915** | 0,0352 |

Mô hình được chọn theo log loss trên validation (hiệu chỉnh bằng cross-validation 5 fold chia theo repo). Tệp mô hình: 2,1 MB.

## 3. Khoảng cách giữa dữ liệu tổng hợp và dữ liệu thật

| Huấn luyện trên | Validation tổng hợp (ROC-AUC / PR-AUC) | Validation CredData (ROC-AUC / PR-AUC) |
| --- | --- | --- |
| Dữ liệu tổng hợp | 0,998 / 0,998 | **0,491 / 0,117** |
| CredData (19 feature) | 0,744 / 0,697 | 0,909 / 0,538 |
| Trộn cả hai (19 feature) | 0,986 / 0,987 | 0,903 / 0,535 |

Mô hình học từ dữ liệu tổng hợp ngang đoán bừa trên dữ liệu thật (PR-AUC 0,117 xấp xỉ tỉ lệ secret 10,7% của validation). Trộn thêm dữ liệu tổng hợp không cải thiện. Mô hình cuối chỉ huấn luyện trên CredData.

## 4. So sánh ở mức dòng, validation

11.775 dòng, 50 repo, 15,9% là secret.

| Phương pháp | Precision | Recall | F1 | FPR |
| --- | --- | --- | --- | --- |
| Regex | 73,89% | 8,92% | 15,91% | 0,60% |
| Regex và entropy | 88,00% | 3,52% | 6,78% | 0,09% |
| Chỉ trích candidate (không ML) | 17,39% | 88,63% | 29,07% | 79,64% |
| Gitleaks 8.30.1 | 89,58% | 20,66% | 33,58% | 0,45% |
| TruffleHog 3.99.7 (không xác minh) | 24,71% | 1,12% | 2,15% | 0,65% |
| **SecretGuard, mức cảnh báo (≥ 0,5)** | 64,81% | 55,95% | 60,06% | 5,75% |
| **SecretGuard, mức chặn (≥ 0,8)** | 78,48% | 36,41% | 49,74% | 1,89% |

ROC-AUC của SecretGuard ở mức dòng: 0,8285 (khoảng tin cậy 0,7935 đến 0,8827); PR-AUC: 0,6442 (0,5836 đến 0,8048).

Chênh lệch F1 của SecretGuard so với từng phương pháp (điểm phần trăm, khoảng tin cậy 95% bootstrap theo repo):

| So với | Mức cảnh báo | Mức chặn |
| --- | --- | --- |
| Regex | +44,14 [+34,56; +56,20] | +33,83 [+23,62; +41,08] |
| Regex và entropy | +53,28 [+48,11; +61,12] | +42,97 [+30,75; +51,62] |
| Chỉ trích candidate | +30,98 [+13,59; +43,30] | +20,67 [−7,73; +36,92] |
| Gitleaks | +26,48 [+17,18; +37,80] | +16,17 [+6,62; +23,46] |
| TruffleHog | +57,91 [+51,26; +69,86] | +47,60 [+34,18; +57,79] |

**Cách đọc công bằng:**

- Regex cũ chỉ bắt 8,9% dòng secret trên dữ liệu thật (62,4% trên dữ liệu tổng hợp): nhiều dòng thật là mật khẩu tự đặt, không có định dạng nào để khớp.
- Tầng ML kéo FPR từ 79,6% (chỉ trích candidate) xuống 5,75% ở mức cảnh báo, đổi lại recall giảm từ 88,6% xuống 56,0%.
- **Gitleaks chính xác hơn và báo nhầm ít hơn** (precision 89,6%, FPR 0,45%) nhưng chỉ bắt 20,7%. F1 của SecretGuard cao hơn vì F1 coi precision và recall ngang nhau; người chỉ chấp nhận rất ít báo nhầm vẫn có lý do chọn Gitleaks.
- **TruffleHog bị thiệt do thiết lập đo:** nó dựa vào bộ phát hiện theo dịch vụ và bước xác minh bằng API, mà ở đây bắt buộc tắt xác minh và chỉ cho nó thấy một dòng.
- **Ở mức chặn, SecretGuard chưa vượt "chỉ trích candidate" một cách vững chắc về F1** (khoảng tin cậy chứa 0).
- **So sánh thiên về SecretGuard:** mô hình được huấn luyện trên chính phân phối của CredData, còn hai công cụ kia thì không.

Tách theo ngữ cảnh đường dẫn (recall / FPR):

| Phương pháp | Thư mục test và mẫu (3.220 dòng, 35,4% secret) | Thư mục khác (8.555 dòng, 8,6% secret) |
| --- | --- | --- |
| Regex | 8,77% / 1,68% | 9,14% / 0,31% |
| Gitleaks | 17,28% / 1,49% | 25,92% / 0,18% |
| TruffleHog | 0,44% / 2,64% | 2,18% / 0,12% |
| SecretGuard cảnh báo | 52,46% / 4,57% | 61,39% / 6,06% |
| SecretGuard chặn | 31,40% / 2,36% | 44,20% / 1,76% |

Rule được kích hoạt nhiều nhất: Gitleaks: `generic-api-key` (356), `jwt` (53), `aws-access-token` (20); TruffleHog: `URI` (69), `Postgres` (6), `MongoDB` (4).

## 5. Chọn ngưỡng (mức dòng, validation)

| Ngưỡng | Precision | Recall | FPR | F1 |
| --- | --- | --- | --- | --- |
| 0,3 | 57,76% | 64,55% | 8,93% | 60,97% |
| 0,4 | 62,86% | 60,81% | 6,80% | 61,82% |
| **0,5 (cảnh báo)** | 64,81% | 55,95% | 5,75% | 60,06% |
| 0,6 | 63,53% | 51,15% | 5,55% | 56,67% |
| 0,7 | 71,33% | 44,90% | 3,41% | 55,11% |
| **0,8 (chặn)** | 78,48% | 36,41% | 1,89% | 49,74% |
| 0,9 | 85,37% | 24,29% | 0,79% | 37,82% |

F1 cao nhất ở 0,4, nhưng ngưỡng cảnh báo là 0,5 để đổi một ít recall lấy precision cao hơn. Ngưỡng chặn 0,8 cân bằng giữa việc ít chặn nhầm (FPR 1,9%) và vẫn bắt được một phần đáng kể (recall 36,4%); ngưỡng 0,9 chặt hơn nhưng chỉ chặn khoảng một phần tư số secret. Đây là quyết định chính sách dựa trên đánh đổi, không phải đáp án duy nhất. Ngưỡng 0,7 mặc định ban đầu được kế thừa từ phiên bản cũ và chưa từng được chọn cho mô hình này. Precision ở 0,6 thấp hơn ở 0,5 do các bậc phẳng của hiệu chỉnh isotonic.

## 6. Độ tin cậy của điểm (mức candidate, validation)

| Khoảng điểm | Số candidate | Điểm trung bình | Tỉ lệ secret thật |
| --- | --- | --- | --- |
| 0,0 – 0,1 | 10.827 | 0,014 | 0,016 |
| 0,1 – 0,2 | 723 | 0,145 | 0,129 |
| 0,2 – 0,3 | 435 | 0,253 | 0,209 |
| 0,3 – 0,4 | 285 | 0,341 | 0,225 |
| 0,4 – 0,5 | 203 | 0,443 | 0,424 |
| 0,5 – 0,6 | 112 | 0,540 | 0,804 |
| 0,6 – 0,7 | 367 | 0,674 | 0,300 |
| 0,7 – 0,8 | 345 | 0,751 | 0,432 |
| 0,8 – 0,9 | 335 | 0,846 | 0,639 |
| 0,9 – 1,0 | 519 | 0,955 | 0,838 |

ECE tổng thể thấp (0,035) vì phần lớn candidate nằm ở dải điểm thấp và được hiệu chỉnh tốt. Ở các dải cao mô hình quá tự tin: điểm 0,955 chỉ ứng với khoảng 84% là secret thật. Giả thuyết (chưa kiểm chứng riêng): lệch tỉ lệ lớp giữa các repo, 22,4% candidate là secret ở tập train nhưng chỉ 10,7% ở validation. **Không diễn giải điểm là xác suất tuyệt đối**; chỉ nói điểm cao hơn thì khả năng là secret cao hơn.

## 7. Phân tích lỗi (validation, production ban đầu, ngưỡng 0,7)

Phễu recall: 1.873 dòng secret; 1.660 dòng (88,6%) có ít nhất một candidate, tức 11,4% mất ngay ở bước trích; 841 dòng (44,9%) bị cảnh báo ở ngưỡng 0,7.

| Loại (nhãn) | Số lỗi / số dòng | Nhận xét |
| --- | --- | --- |
| `Password` (secret) | 348 / 387 | Loại lớn nhất, bỏ sót nhiều nhất; mật khẩu là chuỗi tùy ý, ít dấu hiệu hình thức |
| `NTLM Token`, `Bearer Authorization` (secret) | 104 / 104 | Bỏ sót hoàn toàn; giả thuyết: bộ trích không sinh candidate cho `Authorization: Bearer <token>` |
| `URL Credentials` (secret) | 90 / 100 | Mật khẩu nhúng trong URL |
| `UUID` (không phải secret) | 205 / 1.386 | Báo nhầm UUID |
| `UUID` (secret) | 87 / 312 | Cùng loại mẫu xuất hiện ở cả hai nhãn |
| `JWK` (secret) | 47 / 76 | Khóa dạng JSON |

Ba nguyên nhân cần phân biệt: lỗi của bộ trích (dòng không có candidate), lỗi của mô hình (có candidate nhưng điểm thấp) và nhiễu nhãn (cùng loại mẫu mang cả hai nhãn). Chỉ giả thuyết về nhóm `Bearer` và `Authorization` được xem là lỗi của bộ trích; các giả thuyết khác chưa được kiểm chứng riêng.

## 8. Precision khi tỉ lệ secret ngoài đời thấp

Theo công thức Bayes `Precision(π) = π·TPR / (π·TPR + (1−π)·FPR)` với TPR và FPR đo trên validation:

| Tỉ lệ secret | Cảnh báo (≥ 0,5) | Chặn (≥ 0,8) | Chặn (≥ 0,9) |
| --- | --- | --- | --- |
| 1% | 8,9% | 16,3% | 23,7% |
| 5% | 33,9% | 50,3% | 61,8% |
| 10% | 51,9% | 68,2% | 77,4% |
| 15,9% (validation) | 64,8% | 78,5% | 85,3% |

Con số này vừa bi quan vừa lạc quan: các dòng "không phải secret" của CredData đã bị công cụ khác gắn cờ nên khó hơn dòng mã bình thường (FPR trên toàn bộ mã nhiều khả năng thấp hơn), còn tỉ lệ secret trong toàn bộ mã thấp hơn rất nhiều. Kết luận định tính vẫn vững: khi secret hiếm, phần lớn cảnh báo của bất kỳ hệ thống nào có FPR vài phần trăm sẽ là báo nhầm; vì vậy dùng hai ngưỡng và có cơ chế loại trừ có kiểm soát.

## 9. Kết quả trên tập test CredData

Kết quả dưới đây là lần đánh giá ban đầu của model `production`, sau khi chốt mô hình và ngưỡng. Theo `reports/test_access_log.txt`, lần đánh giá này chạm test hai lần ngày 18/11/2026: một lần cho `src.evaluate` và một lần cho `src.benchmark_tools`.

```bash
python -m src.evaluate --models production --sources creddata --threshold 0.8
python -m src.benchmark_tools --model production --sources creddata --gitleaks <gitleaks.exe> --trufflehog <trufflehog.exe> --warn-threshold 0.5 --threshold 0.8
```

Tập test: 7.438 dòng, 51 repo, 22,30% là secret (validation: 15,9%). Ba phương pháp theo yêu cầu đề tài. Phương pháp 3 là pipeline đầy đủ: regex vừa là một nguồn candidate vừa là feature, entropy là feature, và mô hình ML phân loại. Hai hàng cuối là đối chứng bên ngoài.

| Phương pháp | Precision | Recall | F1 | FPR |
| --- | --- | --- | --- | --- |
| 1. Regex | 87,20% | 17,24% | 28,79% | 0,73% |
| 2. Regex và entropy | 65,38% | 1,02% | 2,02% | 0,16% |
| 3. Pipeline đầy đủ, mức cảnh báo (≥ 0,5) | 82,30% | 64,20% | 72,13% | 3,96% |
| 3. Pipeline đầy đủ, mức chặn (≥ 0,8) | 87,84% | 48,34% | 62,36% | 1,92% |
| Gitleaks 8.30.1 | 92,16% | 25,50% | 39,94% | 0,62% |
| TruffleHog 3.99.7 (không xác minh) | 38,46% | 1,21% | 2,34% | 0,55% |

ROC-AUC mức dòng: 0,8712 (khoảng tin cậy 0,8001 đến 0,9086); PR-AUC: 0,7734 (0,5578 đến 0,8525). Ở mức chặn: recall 48,34% (Wilson 45,94% đến 50,75%), FPR 1,92% (1,60% đến 2,31%).

Chênh lệch F1 của pipeline so với từng phương pháp (điểm phần trăm, khoảng tin cậy 95% bootstrap theo repo):

| So với | Mức cảnh báo | Mức chặn |
| --- | --- | --- |
| Regex | +43,34 [+24,36; +49,92] | +33,58 [−0,57; +44,04] |
| Regex và entropy | +70,11 [+50,91; +75,64] | +60,35 [+27,65; +67,47] |
| Chỉ trích candidate | +29,16 [+18,66; +41,81] | +19,39 [+3,28; +30,20] |
| Gitleaks | +32,19 [+11,94; +46,06] | +22,42 [−11,69; +38,74] |
| TruffleHog | +69,79 [+50,23; +74,91] | +60,03 [+26,96; +67,06] |

Tách theo ngữ cảnh đường dẫn (recall / FPR):

| Phương pháp | Thư mục test và mẫu (4.295 dòng, 31,20% secret) | Thư mục khác (3.143 dòng, 10,15% secret) |
| --- | --- | --- |
| Regex | 20,45% / 1,08% | 3,76% / 0,35% |
| Regex và entropy | 0,82% / 0,14% | 1,88% / 0,18% |
| Chỉ trích candidate | 95,30% / 71,61% | 91,85% / 69,48% |
| Gitleaks | 27,39% / 1,22% | 17,55% / 0,00% |
| TruffleHog | 0,60% / 0,58% | 3,76% / 0,53% |
| Pipeline cảnh báo | 64,25% / 7,38% | 63,95% / 0,39% |
| Pipeline chặn | 48,73% / 3,59% | 46,71% / 0,18% |

Ở mức chặn, precision / recall theo ngữ cảnh: thư mục test và mẫu 86,03% / 48,73%; thư mục khác 96,75% / 46,71%.

Phễu recall: 1.659 dòng secret; 1.570 dòng (94,64%) có ít nhất một candidate, tức 5,36% mất ngay ở bước trích; 802 dòng (48,34%) đạt mức chặn.

Lỗi nhiều nhất ở mức chặn (số lỗi / số dòng): `Password` 147/154; `PEM Private Key` 124/124; `UUID` (nhãn không phải secret) 104/584; `Secret` 99/144; `Token` 69/116; `Auth` 59/65.

Rule được kích hoạt nhiều nhất: Gitleaks: `generic-api-key` (335), `aws-access-token` (153), `jwt` (20); TruffleHog: `URI` (17), `Postgres` (17), `GoogleGeminiAPIKey` (7).

**Cách đọc:**

- Ở lần đo production ban đầu, recall mức cảnh báo trên test là 64,2% (validation 56,0%) và FPR 3,96% (validation 5,75%). Đây là so sánh của phiên bản production cũ; không dùng để kết luận về `creddata_candidate_v3`. Không so trực tiếp precision giữa hai tập vì tỉ lệ secret khác nhau (22,3% so với 15,9%).
- Ở mức cảnh báo, pipeline vượt mọi phương pháp so sánh về F1, khoảng tin cậy không chứa 0.
- Ở mức chặn, F1 vượt Regex và Gitleaks **chưa vững**: khoảng tin cậy chứa 0 (cận dưới −0,57 và −11,69). Gitleaks vẫn có precision cao hơn (92,2% so với 87,8%) và FPR thấp hơn (0,62% so với 1,92%), nhưng recall chỉ bằng một nửa (25,5% so với 48,3%).
- Pipeline mạnh nhất ở thư mục không phải test và mẫu: recall 64,0% với FPR chỉ 0,39% ở mức cảnh báo. Ở thư mục test và mẫu FPR cao hơn nhiều (7,38%), phù hợp với việc bộ dữ liệu coi credential trong thư mục test là secret.
- `PEM Private Key` bị bỏ sót hoàn toàn (124/124) ở lần production ban đầu. Phân tích luồng import/training sau đó xác nhận value nhiều dòng bị để trống và feature builder cũ bỏ qua các positive này; kết quả sửa lỗi trên cùng test được báo riêng, chỉ mang tính thăm dò tại mục 9.1.
- TruffleHog bị thiệt do thiết lập đo (tắt xác minh, chỉ thấy một dòng). So sánh vẫn thiên về pipeline vì mô hình được huấn luyện trên phân phối CredData.

### 9.1 Đánh giá thăm dò sau cải thiện candidate

Sau khi phân tích các lỗi test của `production`, candidate được bổ sung các mẫu password và PEM; mô hình `creddata_candidate_v3` được huấn luyện trên train và chọn ngưỡng bằng validation. Vì hướng sửa đã được gợi ý bởi lỗi trên test cũ, kết quả dưới đây là **post-hoc/exploratory**, không phải đánh giá độc lập. Đã chạy đúng một lần inference test thành công với ngưỡng 0,8; trước đó có một lần khởi chạy ghi log nhưng dừng trước khi inference do console Windows không mã hóa được tiếng Việt. Vì vậy `test_access_log.txt` có tổng cộng bốn dòng: hai lần đo ban đầu, một lần dừng trước inference và một lần đánh giá thăm dò thành công.

| Model trên cùng test | Precision | Recall | F1 | FPR |
| --- | --- | --- | --- | --- |
| `production` ban đầu (ngưỡng 0,8) | 87,84% | 48,34% | 62,36% | 1,92% |
| `creddata_candidate_v3` thăm dò (ngưỡng 0,8) | 87,20% | 58,71% | 70,17% | 2,47% |

Ở lần thăm dò, recall tăng 10,37 điểm phần trăm và F1 tăng 7,81 điểm; FPR tăng 0,55 điểm và precision giảm 0,64 điểm. Pipeline phát hiện 974/1.659 dòng secret, so với 802/1.659 của production ban đầu. Độ phủ candidate tăng từ 1.570/1.659 (94,64%) lên 1.613/1.659 (97,23%).

| Loại lỗi trên test | Production ban đầu | `creddata_candidate_v3` thăm dò |
| --- | --- | --- |
| `Password` bỏ sót | 147/154 | 140/154 |
| `PEM Private Key` bỏ sót | 124/124 | 2/124 |

PEM được cải thiện rõ nhưng password vẫn là hạn chế lớn: model mới vẫn bỏ sót 90,9% mẫu Password ở ngưỡng 0,8. Tách 140 lỗi Password theo `errors_creddata.csv`: **3/140 (2,1%) không có candidate**, còn **137/140 (97,9%) có ít nhất một candidate nhưng điểm cao nhất của dòng dưới 0,8**. Điều này cho thấy phần lớn lỗi xảy ra sau khi dòng đã có candidate, nên ưu tiên kiểm tra feature/khả năng phân loại và điểm số, thay vì chỉ mở rộng bộ trích. Tuy nhiên, `co_candidate` chỉ xác nhận có candidate trên dòng, không xác nhận candidate đó trùng với giá trị Password thật; do dữ liệu đã che giá trị nên chưa thể khẳng định cả 137 dòng đều là lỗi phân loại thay vì candidate không đúng giá trị. Đánh giá validation độc lập với test cho `creddata_candidate_v3` tại ngưỡng này đạt precision 74,01%, recall 44,10%, F1 55,27%, FPR 2,93%; 48/387 Password và 35/42 PEM được phát hiện. Hạ ngưỡng xuống 0,5 trên validation tăng recall lên 61,93% nhưng FPR cũng tăng lên 6,15%, nên không tự động thay ngưỡng chặn.

Nguyên nhân đã xác nhận trong luồng dữ liệu/code:

- CredData chỉ giữ dòng đầu của mẫu nhiều dòng, đặt `multiline=1` và để `value` rỗng. Trước sửa, `build_features.py` bỏ qua các dòng secret không định vị được value; vì vậy các PEM nhiều dòng không tạo nhãn dương cho mô hình. Ngoài ra, regex PEM cần nhận dạng đúng header `BEGIN ... PRIVATE KEY`.
- Bản sửa dùng header PEM làm candidate dương khi metadata cho biết đó là PEM nhiều dòng. Runtime vẫn chấm từng dòng và nhận diện header; chưa ghép toàn bộ khối PEM thành một candidate nhiều dòng.
- Password có nhiều dạng ngữ cảnh và giá trị ngắn/tùy ý. Bổ sung trích xuất cho đối số CLI, lời gọi credential, giá trị mặc định từ biến môi trường và cú pháp SQL đã tăng độ phủ validation từ 314/387 lên 367/387; số phát hiện ở ngưỡng 0,8 tăng từ 15/387 lên 48/387, nhưng kết quả test cho thấy vấn đề chưa được giải quyết.

Các báo cáo chi tiết nằm ở `secret-detector/reports/creddata_candidate_v3/` và `secret-detector/reports/creddata_candidate_v3_val/`. Model này vẫn là thí nghiệm, chưa được thay vào production.

### 9.2 Thực nghiệm ablation: Regex, entropy và ML

Để kiểm tra riêng đóng góp của các thành phần, cố định bộ trích candidate, dữ liệu train, XGBoost và hiệu chỉnh isotonic; chỉ thay đổi feature đầu vào mô hình. Bốn biến thể được huấn luyện lại trên 48.116 candidate train: đủ 36 feature; bỏ entropy (35); bỏ metadata Regex gồm 6 cột `regex_type_*` và `source_regex` (29); bỏ cả hai nhóm (28). Candidate vẫn được sinh bởi cùng bộ trích có Regex trong mọi biến thể. Do đó đây là ablation **feature của mô hình**, không phải thí nghiệm loại Regex khỏi bước trích candidate.

Đánh giá trên validation CredData: 11.775 dòng, 50 repository, 1.873 dòng secret; chấm runtime đủ 14.911 candidate, kể cả candidate của dòng không được dùng làm nhãn train do không định vị được value. Hai ngưỡng 0,5 và 0,8 được giữ cố định như mức cảnh báo/chặn. Khoảng tin cậy của chênh lệch F1 tính bằng bootstrap ghép cặp theo repository (1.000 lần, seed 42).

| Biến thể | Feature | Precision / Recall / F1 / FPR @ 0,5 | Precision / Recall / F1 / FPR @ 0,8 | ROC-AUC / PR-AUC |
| --- | ---: | --- | --- | --- |
| Đủ feature | 36 | 65,57% / 61,93% / **63,70%** / 6,15% | 74,01% / 44,10% / **55,27%** / 2,93% | 0,8760 / 0,6937 |
| Bỏ entropy | 35 | 66,00% / 58,04% / 61,76% / 5,66% | 74,46% / 42,50% / 54,11% / 2,76% | 0,8745 / 0,6916 |
| Bỏ metadata Regex | 29 | 66,08% / 62,09% / 64,02% / 6,03% | 65,85% / 43,14% / 52,13% / 4,23% | 0,8717 / 0,6752 |
| Bỏ entropy và metadata Regex | 28 | 65,17% / 57,93% / 61,33% / 5,86% | 74,00% / 41,64% / 53,30% / 2,77% | 0,8752 / 0,6844 |

Ở mức cảnh báo, đủ feature cải thiện F1 **1,94 điểm phần trăm** so với bỏ entropy (CI 95%: +0,07 đến +5,05 điểm); khi bỏ cả entropy lẫn metadata Regex, cải thiện là **2,37 điểm** (CI: +0,28 đến +5,36). Riêng bỏ metadata Regex cho F1 nhỉnh hơn 0,32 điểm, nhưng CI của chênh lệch đủ feature trừ biến thể này chứa 0 (−2,31 đến +1,44), nên chưa chứng minh được lợi ích ở ngưỡng này. Ở mức chặn, đủ feature có F1 cao hơn 1,16 điểm so với bỏ entropy, 3,14 điểm so với bỏ metadata Regex và 1,97 điểm so với bỏ cả hai; các CI 95% lần lượt là [−0,75; +3,71], [−0,24; +5,62] và [−0,01; +4,47], đều chứa 0. Vì vậy đóng góp riêng của từng nhóm feature ở ngưỡng chặn chưa có ý nghĩa thống kê rõ.

Đối chứng trên cùng validation và bộ trích: Regex đơn đạt F1 17,30% (recall 9,77%, FPR 0,61%); Regex + entropy dạng luật đạt F1 6,78% (recall 3,52%, FPR 0,09%); chỉ trích candidate đạt F1 28,96% (recall 92,95%, FPR 84,91%). Pipeline đủ feature đạt F1 63,70% ở ngưỡng 0,5 và 55,27% ở ngưỡng 0,8. Chênh lệch F1 so với cả ba đối chứng đều có CI bootstrap 95% dương ở hai ngưỡng. Kết quả cho thấy ML giúp lọc candidate và tạo đánh đổi recall–báo nhầm tốt hơn các baseline đơn giản; không chứng minh rằng từng feature Regex/entropy luôn làm mô hình tốt hơn, đặc biệt tại ngưỡng chặn.

Kết luận giới hạn ở validation CredData. Tập này đã được dùng nhiều lần để chọn mô hình/ngưỡng, còn test đã bị dùng cho phân tích và sửa lỗi nên không dùng lại để xác nhận ablation. Lần đánh giá test của `creddata_candidate_v3` ở mục 9.1 chỉ là thăm dò. Chi tiết và lệnh tái lập: `secret-detector/src/ablation_experiment.py`; kết quả máy đọc được: `secret-detector/reports/feature_ablation_validation.json`.

### 9.3 So sánh vận hành trên repository hoàn chỉnh

Benchmark CredData trước đây dựng một file riêng cho từng dòng đã gán nhãn, do đó giữ đường dẫn tương đối nhưng không giữ các dòng lân cận. Bổ sung này chạy trên ba shallow clone sạch, giữ nguyên cấu trúc file và ngữ cảnh trong từng repository: `psf/requests`, `expressjs/express` và `gin-gonic/gin`. Ba phiên bản được cố định theo commit ghi trong bảng. Với mỗi repo, tạo một snapshot từ các file Git-tracked được SecretGuard hỗ trợ (quy tắc phần mở rộng/thư mục/tên file của `main.py`, giới hạn 1 MB); cả ba công cụ nhận đúng cùng snapshot. Các file cấu hình/ignore riêng của scanner không đưa vào để tránh một công cụ có cấu hình ưu tiên. SecretGuard dùng `creddata_candidate_v3`, cảnh báo ≥ 0,5 và chặn ≥ 0,8; Gitleaks 8.30.1 bật redaction; TruffleHog 3.99.7 tắt xác minh/API. Mỗi lệnh có một lượt khởi động và ba lượt đo trên cùng Windows 11/Python 3.14.0.

| Repository (commit) | File / dòng cùng phạm vi | SecretGuard: cảnh báo / chặn | Gitleaks | TruffleHog | Thời gian trung vị SecretGuard / Gitleaks / TruffleHog |
| --- | ---: | ---: | ---: | ---: | --- |
| `psf/requests` (`76dfda3d`) | 66 / 15.245 | 60 / 38 | 0 | 12 | 3,122 / 0,401 / 0,869 giây |
| `expressjs/express` (`43fca52d`) | 165 / 27.032 | 74 / 49 | 0 | 0 | 4,476 / 0,361 / 0,860 giây |
| `gin-gonic/gin` (`eb4d4b52`) | 120 / 29.291 | 75 / 25 | 3 | 0 | 4,141 / 0,395 / 0,881 giây |

Đây là **số cảnh báo**, không phải số secret đã xác nhận. Không có ground truth được gán nhãn độc lập cho toàn bộ ba repository, nên không tính precision/recall/F1 hoặc suy ra 60–75 cảnh báo SecretGuard là secret thật hay false positive. Khác biệt số cảnh báo có thể do detector, bộ lọc và cách gộp kết quả. Dù đã cân bằng tập file đầu vào và giữ cấu trúc repository, ngữ nghĩa phát hiện vẫn khác: SecretGuard chấm candidate theo từng dòng, còn Gitleaks/TruffleHog áp dụng detector, parser và cách gom kết quả riêng. TruffleHog không xác minh qua API; các số của nó không đại diện cho chế độ xác minh bật.

**Nhận xét khách quan:** trong ba lượt quét này Gitleaks nhanh nhất (0,370–0,397 giây) và có ít cảnh báo nhất (0–3); TruffleHog mất 0,863–0,874 giây và phát hiện 12 kết quả ở `requests`; SecretGuard lâu hơn (3,061–4,461 giây) và tạo nhiều cảnh báo hơn, gồm 25–49 ở ngưỡng chặn. Điều này cho thấy SecretGuard có chi phí thời gian và khối lượng triage cao hơn trên các repo được chọn; vì chưa thẩm định nhãn nên không thể kết luận các cảnh báo nhiều hơn là recall tốt hơn hay báo nhầm nhiều hơn. Ngược lại, ít cảnh báo hơn của Gitleaks/TruffleHog cũng không chứng minh độ chính xác cao hơn trên các repo này.

Trên benchmark có nhãn CredData ở mục 9, Gitleaks có precision/FPR tốt hơn pipeline production ban đầu tại ngưỡng chặn (92,16% / 0,62% so với 87,84% / 1,92%), còn recall thấp hơn (25,50% so với 48,34%). Chênh lệch F1 là +22,42 điểm cho SecretGuard nhưng CI bootstrap theo repo là [−11,69; +38,74], chứa 0. Vì vậy **chưa có đủ bằng chứng thống kê để kết luận SecretGuard vượt Gitleaks ở chế độ ngăn chặn**. Kết quả test của `creddata_candidate_v3` đã được gợi ý bởi lỗi trên test cũ nên chỉ thăm dò; không dùng nó để xác nhận ưu thế mới.

| Phương pháp | Ưu điểm quan sát được | Hạn chế cần cân nhắc |
| --- | --- | --- |
| SecretGuard | Cho phép hai ngưỡng cảnh báo/chặn; trên CredData bắt được nhiều secret hơn Gitleaks ở ngưỡng chặn; có thể học tín hiệu ngữ cảnh từ candidate. | Chậm hơn rõ rệt trong phép đo toàn repo; nhiều cảnh báo cần triage; học từ CredData và chấm theo dòng nên có thể lệch miền, chưa xử lý đầy đủ bí mật nhiều dòng. |
| Gitleaks | Thời gian thấp nhất trong phép đo toàn repo; trên CredData có precision cao và FPR thấp; có bộ quy tắc nhận diện định dạng cụ thể. | Recall thấp hơn SecretGuard trên CredData; có thể bỏ qua secret tùy biến/không khớp mẫu; cảnh báo ít trong repo không chứng minh rằng không có secret bị bỏ sót. |
| TruffleHog | Có detector theo loại credential/dịch vụ và hỗ trợ quy trình xác minh; phát hiện được kết quả ở `requests` khi chạy không xác minh. | Trong thực nghiệm này xác minh bị tắt để không gọi API; do đó không đo được lợi ích giảm báo nhầm từ verify, và kết quả phụ thuộc detector/config. |

Kết luận phù hợp hiện tại là **các công cụ có đánh đổi khác nhau và có thể bổ sung cho nhau**, không phải một công cụ luôn vượt trội. Bằng chứng trên repository hoàn chỉnh hiện chỉ là đo vận hành/khối lượng cảnh báo trên ba repo, chưa phải đánh giá độ chính xác. Để kết luận thống kê trên full repo cần chọn trước nhiều repo độc lập, thiết lập ground truth (bao gồm kiểm tra các vùng không bị cảnh báo), rồi tính recall/FPR và CI ghép cặp theo repo. Báo cáo tổng hợp có thể đưa vào Word: `secret-detector/reports/full_repo_comparison.md`; báo cáo từng repo, số commit, thời gian từng lượt và overlap theo file nằm trong `secret-detector/reports/full_repo_{requests,express,gin}.md` và `.json`. Lệnh tái lập: `python -m src.benchmark_full_repo --repo <clone> --model creddata_candidate_v3 --gitleaks <gitleaks> --trufflehog <trufflehog> --repeat 3`.

### 9.4 Rà soát trùng lặp và thí nghiệm trên dữ liệu sạch

Chuẩn hóa khóa so khớp bằng Unicode NFKC, đổi CRLF/CR thành LF, bỏ khoảng trắng đầu/cuối; giữ nguyên chữ hoa/thường và khoảng trắng bên trong. Chỉ khóa so khớp được chuẩn hóa, văn bản đưa vào pipeline vẫn giữ nguyên. Trước khi làm sạch, tỷ lệ dòng trùng nội bộ là 35,84% ở train, 34,69% ở validation và 37,87% ở test. Overlap chéo: train→validation 322 dòng/133 văn bản; train→test 551/200; validation→test 215/31. Có **98 văn bản mâu thuẫn nhãn**, tương ứng 1.392 dòng (train 1.214, validation 96, test 82). Không thể xác định nhãn đúng chỉ từ văn bản vì ngữ cảnh repository khác nhau, nên loại toàn bộ các nhóm mâu thuẫn thay vì tự sửa nhãn.

Tạo bộ dữ liệu riêng `creddata_dedup_v1`, không ghi đè CredData, model production hay model/report thí nghiệm cũ. Giữ validation sau khi loại nhóm mâu thuẫn và trùng nội bộ; loại khỏi train mọi văn bản xuất hiện ở validation hoặc test gốc; loại khỏi test các văn bản trùng train gốc hoặc validation; mỗi tập chỉ giữ một bản cho mỗi khóa văn bản. Kết quả sạch không còn overlap nội bộ, chéo nội dung hoặc repository:

| Tập sạch | Dòng | Repo | Secret / không secret |
| --- | ---: | ---: | ---: |
| Train | 28.564 | 234 | 4.756 / 23.808 |
| Validation | 7.668 | 50 | 1.101 / 6.567 |
| Test thăm dò | 4.406 | 51 | 859 / 3.547 |

Huấn luyện lại bằng cùng `train_ml.py` và cấu hình hiện có: 36 feature, GroupKFold 5 fold theo repo; model được chọn theo log-loss validation là XGBoost + isotonic (0,1841). Ngưỡng tối đa F1 **0,3118** được chọn trên validation sạch bằng model mới, rồi dùng chung cho model cũ và mới. Bảng dưới là trên cùng test con đã khử trùng lặp; các CI 95% dùng bootstrap theo repo (1.000 lần, seed 42):

| Model | Precision | Recall | F1 | FPR | PR-AUC |
| --- | --- | --- | --- | --- | --- |
| `creddata_candidate_v3` (trước làm sạch) | 77,71% [62,05%; 86,43%] | 78,35% [61,80%; 84,16%] | 78,03% [65,19%; 84,18%] | 5,44% [2,21%; 10,07%] | 83,00% [62,67%; 91,22%] |
| `creddata_dedup_v1` (train sạch) | 78,22% [61,93%; 87,13%] | 77,76% [59,91%; 84,43%] | 77,99% [63,87%; 84,81%] | 5,24% [1,94%; 9,90%] | 83,00% [62,79%; 91,03%] |

Chênh lệch ghép cặp (mới trừ cũ) tại cùng ngưỡng: precision +0,51 điểm % (CI [−0,88; +2,21]); recall −0,58 ( [−3,58; +1,19]); F1 −0,04 ([−2,00; +1,14]); FPR −0,20 ([−0,53; +0,09]); PR-AUC +0,01 ([−0,69; +0,89]). Tất cả khoảng tin cậy đều chứa 0, nên kết quả này **không chứng minh mô hình sạch tốt hơn**. Ở ngưỡng cố định 0,8, F1 lần lượt là 62,64% và 59,13%; recall 48,89% và 44,47%, FPR 1,75% và 1,44%.

Đây chỉ là phân tích độ nhạy: test CredData đã được xem trong các phân tích trước; tập test con còn 4.406/7.438 dòng và khác phân phối so với test gốc, nên không so trực tiếp hai bộ số. CI trên validation là có điều kiện theo ngưỡng đã chọn, không điều chỉnh cho quá trình tìm ngưỡng. Kiểm tra thư mục dữ liệu cục bộ chỉ thấy CredData và dữ liệu tổng hợp tự sinh, không có bộ dữ liệu độc lập có nhãn/repository riêng để kiểm tra trùng với CredData. Vì vậy yêu cầu xác nhận trên holdout độc lập **chưa hoàn tất**; không dùng dữ liệu tổng hợp thay thế và chưa promote model mới.

Báo cáo chi tiết, số liệu và lệnh tái lập: [creddata_dedup_v1.md](secret-detector/reports/creddata_dedup_v1_final/creddata_dedup_v1.md), [creddata_dedup_v1_data_audit.json](secret-detector/reports/creddata_dedup_v1_data_audit.json), script làm sạch [clean_creddata.py](secret-detector/src/clean_creddata.py) và script đánh giá [evaluate_dedup_experiment.py](secret-detector/src/evaluate_dedup_experiment.py). Dữ liệu sạch nằm trong `secret-detector/data/experiments/` (được gitignore); model mới chỉ ở `models/experiments/creddata_dedup_v1/`.

## 10. Thời gian xử lý

Đo bằng `python -m src.measure_time`, chỉ dùng tập validation 5.000 dòng, không chạm test. Mỗi phép đo bỏ lần chạy khởi động, sau đó lặp 3 lần và lấy trung vị. Lần đo kiểm tra lại trong báo cáo này chạy trên CPU Intel64 Family 6 Model 186 Stepping 2 (GenuineIntel), 16 luồng logic, RAM 16 GB, Windows 11 (10.0.26300), Python 3.14.0 và scikit-learn 1.9.0.

**Tiêu chí (NFR6), đặt trước khi đo:** một lần commit điển hình (tối đa 20 file, mỗi file khoảng 200 dòng) hoàn tất bước quét trong không quá 5 giây.

```bash
python -m src.measure_time --model production --repeat 3 --output <result.json>
# đo end-to-end trên từng repo riêng; dùng cùng cấu hình và cùng máy:
python -m src.measure_time --model production --repeat 3 --repo-path <repo-20-files> --output <repo-20-files.json>
python -m src.measure_time --model production --repeat 3 --repo-path <repo-79-files> --output <repo-79-files.json>
```

Hai cấu hình repo được tạo từ các dòng validation với seed cố định, cùng cách chạy `main.py --mode full --no-report`. Vì vậy phép đo end-to-end gồm khởi động Python, nạp mô hình và quét nhưng **không** gồm gửi kết quả tới backend. A gần với tiêu chí NFR6; B thể hiện tác động của một repo có nhiều file:

- **A:** 20 file, 200 dòng nội dung mỗi file; do file kết thúc bằng newline, `main.py` đếm 4.020 dòng.
- **B:** 79 file, tổng cộng 3.330 dòng.

### 10.1 Thông lượng (cùng 5.000 dòng)

| Phương pháp | A: ms / 1.000 dòng | A: dòng / giây | B: ms / 1.000 dòng | B: dòng / giây |
| --- | --- | --- | --- | --- |
| Regex | 12,1 | 82.536 | 12,2 | 81.915 |
| Regex và entropy | 12,3 | 81.290 | 13,4 | 74.644 |
| Chỉ trích candidate | 31,0 | 32.300 | 32,9 | 30.362 |
| Pipeline ML đầy đủ | 126,6 | 7.899 | 127,1 | 7.869 |

Pipeline ML chậm hơn Regex khoảng 10,4 đến 10,5 lần ở hai lần đo.

### 10.2 Phân rã pipeline ML

| Giai đoạn | A: ms (tỉ lệ) | B: ms (tỉ lệ) |
| --- | --- | --- |
| Trích candidate | 178 (30,2%) | 179 (30,0%) |
| Tính feature | 340 (57,5%) | 352 (58,8%) |
| Dựng bảng | 32 (5,5%) | 30 (5,1%) |
| Dự đoán (mô hình) | 40 (6,8%) | 37 (6,2%) |

Có 6.040 candidate (trung bình 1,21 candidate mỗi dòng); kết quả khớp với `scoring.score_lines`. Tính feature vẫn chiếm nhiều thời gian nhất (57,5% đến 58,8%).

### 10.3 Độ trễ thực tế

| Phép đo | A: 20 file | B: 79 file |
| --- | --- | --- |
| Quét một file 200 dòng (trung vị / p95) | 50,3 ms / 67,7 ms | 50,3 ms / 71,2 ms |
| `main.py` end-to-end (trung vị; khoảng min–max) | 2,78 s (2,75–3,04 s; 4.020 dòng) | 3,93 s (3,77–4,12 s; 3.330 dòng) |

Ở phép đo hook thực tế đã ghi nhận trước đó, commit 20 file, 4.020 dòng mất trung vị 2,43 s (các lần chạy: 3,11 / 2,43 / 2,19 s), gồm quét và một lần gọi backend cục bộ. Đây là số đo riêng trên Windows 11 build 26200, không gộp với lần đo kiểm soát mới trên build 26300.

**Đánh giá NFR6:** các phép đo quét end-to-end hiện có cho repo 20 file / 4.020 dòng (2,78 s, không gọi backend) và lần commit thực tế 20 file / 4.020 dòng (2,43 s, backend cục bộ) đều dưới ngưỡng 5 giây. Repo lớn hơn 79 file / 3.330 dòng mất 3,93 s cho bước quét. Vì phép đo `main.py` dùng `--no-report`, không bao gồm độ trễ backend; nếu backend từ xa chạm timeout 5 giây thì tổng thời gian hook có thể vượt NFR6. Do đó kết luận đạt chỉ áp dụng cho cấu hình và dữ liệu đã đo, không bảo đảm cho backend chậm hoặc commit có mật độ candidate cao hơn.

Các số cũ `main.py` 7,82 s và 5,27 s không dùng làm kết quả chuẩn: bản ghi cũ có `scanned: {}`. Khi tái hiện trên Windows, tiến trình con dùng code page mặc định có thể phát sinh `UnicodeEncodeError` khi in báo cáo tiếng Việt; phiên bản đo cũ không kiểm tra mã thoát và vẫn lưu thời gian dù không lấy được số file/dòng. Công cụ đo đã được sửa để chạy đầu ra UTF-8, kiểm tra trạng thái tiến trình và báo lỗi nếu thiếu số liệu quét; các kết quả A/B ở trên được đo lại sau sửa.

Thời gian B cao hơn A dù số dòng thấp hơn, nhưng B có gần bốn lần số file. Chênh lệch có thể đến từ việc duyệt/mở nhiều file hơn và khác biệt nội dung, mật độ candidate; chi phí khởi động Python/mô hình cũng nằm trong cả hai số. Phép đo chưa tách riêng đóng góp của từng yếu tố. Vì vậy nên so sánh theo cùng kích thước, mật độ candidate và môi trường, đồng thời báo khoảng min–max thay vì coi một số đơn lẻ là hằng số.

Các số Gitleaks 61,71 s / 403,46 s và TruffleHog 2,07 s / 9,96 s trước đây không được dùng để xếp hạng: các công cụ không quét cùng tập file hoặc cùng cấu hình loại trừ, đặc biệt ở lần B. Đã bổ sung phép đo thời gian trên ba clone sạch và cùng snapshot file tại mục 9.3; các số đó chỉ mô tả thời gian/quy mô cảnh báo trên repo đã chọn, không phải hiệu quả phát hiện do thiếu ground truth. Khác biệt Go/Python có thể ảnh hưởng chi phí khởi động; số đo toàn repo mới cho thấy thời gian pipeline Python vẫn cao hơn ở cấu hình đã thử.

Model card ghi mô hình được lưu bằng scikit-learn 1.9.0; môi trường đo kiểm tra lại cũng dùng 1.9.0. `requirements.txt` được ghim đúng phiên bản này để tránh cảnh báo `InconsistentVersionWarning` như ở lần đo cũ.

## 11. Tái lập

Xem mục "Tái lập thực nghiệm" trong [README](../README.md). Mỗi mô hình có `models/experiments/<tên>/model_card.json` (thời điểm huấn luyện, số mẫu, tỉ lệ lớp, chỉ số validation, các feature quan trọng, định nghĩa nhãn); scikit-learn được ghim trong `secret-detector/requirements.txt` theo phiên bản dùng để lưu mô hình.

## 12. Các yếu tố có thể ảnh hưởng đến tính hợp lệ

### Về cách đánh giá

- Validation đã dùng nhiều lần (thiết kế feature, chọn mô hình, chọn ngưỡng) nên có thể lạc quan. Test ban đầu được đo với production; sau khi xem lỗi Password/PEM, các sửa đổi được thiết kế để xử lý chính các nhóm lỗi này. Lần chạy `creddata_candidate_v3` do đó chỉ là exploratory; không dùng nó để khẳng định mô hình tổng quát hóa độc lập. Cần một holdout mới để xác nhận.
- Validation và test khác nhau về phân phối: tỉ lệ secret là 15,9% và 22,3%; tỉ lệ dòng thuộc thư mục test và mẫu là 27,4% (3.220/11.775) và 57,7% (4.295/7.438). Precision và F1 phụ thuộc tỉ lệ secret nên không so trực tiếp giữa hai tập; recall và FPR so sánh được tốt hơn, nhưng cũng bị ảnh hưởng bởi tỉ lệ dòng thuộc thư mục test và mẫu.
- Độ không đồng đều giữa các repo làm khoảng tin cậy rộng (test: ROC-AUC 0,80 đến 0,91; PR-AUC 0,56 đến 0,85 với 51 repo). Ở mức chặn, chênh lệch F1 so với Regex và Gitleaks có khoảng tin cậy chứa 0 nên chưa kết luận được.

### Về tính công bằng của so sánh

- So sánh CredData có nhãn vẫn thiên về pipeline: mô hình huấn luyện trên chính phân phối CredData, còn Gitleaks và TruffleHog thì không; mỗi dòng được chuyển thành một file riêng nên mất ngữ cảnh dòng lân cận.
- Benchmark full-repo giữ cấu trúc file và cân bằng danh sách file đầu vào trên ba repo, nhưng chưa có ground truth hoàn chỉnh; cấu hình/ignore scanner riêng bị bỏ qua và TruffleHog vẫn chạy không xác minh. Kết quả chỉ dùng mô tả thời gian, số cảnh báo và overlap theo file; detector và ngữ nghĩa phát hiện giữa các công cụ vẫn khác nhau.
- Cả benchmark dòng và full repo đều không xác minh credential bằng API. Đây là lựa chọn an toàn, nhưng không đo được lợi ích xác minh của TruffleHog.

### Về dữ liệu

- CredData chỉ gồm các dòng nghi vấn đã được công cụ gắn cờ, giá trị đã làm mờ, nhãn có thể nhiễu (cùng loại mẫu như UUID mang cả hai nhãn). Quy tắc "credential trong thư mục test là secret" là lựa chọn của bộ dữ liệu và làm FPR ở thư mục test và mẫu cao hơn hẳn (7,38% so với 0,39% ở mức cảnh báo).
- Các dòng "không phải secret" đã bị công cụ khác gắn cờ nên khó hơn mã bình thường; ngược lại, tỉ lệ secret trong mã thật thấp hơn nhiều. Vì vậy precision ngoài đời có thể khác xa số đo (xem mục 8).

### Về mô hình và lỗi

- Hiệu chỉnh xác suất bị ảnh hưởng bởi lệch tỉ lệ lớp giữa các repo. Độ tin cậy của điểm (mục 6) chỉ được đo trên validation, chưa đo lại trên test.
- Trước cải thiện, bộ trích candidate làm mất 5,36% dòng secret trên test (11,4% trên validation) trước khi đến mô hình. Với `creddata_candidate_v3`, số liệu thăm dò test là 2,77% không có candidate (46/1.659); đây vẫn chưa phải bằng chứng độc lập.
- Nguyên nhân PEM đã được truy ra ở dữ liệu: value nhiều dòng bị importer bỏ trống, trong khi feature builder cũ bỏ qua positive không có value. Bản sửa gán nhãn candidate ở header PEM; model thăm dò bỏ sót 2/124 PEM nhưng chưa ghép toàn bộ khối PEM trong runtime.
- Password tiếp tục là điểm yếu đã đo được, không chỉ là giả thuyết: model thăm dò bỏ sót 140/154 trên test và 339/387 trên validation ở ngưỡng 0,8.
- `main.py` loại cứng các thư mục tên `data`, `build`, `dist`, `venv`, `secret-detector`...; mã thật nằm trong thư mục có tên như vậy sẽ không được quét và bị bỏ sót im lặng.

### Chưa đo

- Độ dao động giữa các lần huấn luyện với seed khác nhau.
- Hiệu năng khi quét lịch sử commit.
- Hiệu quả ở quy mô một tổ chức.
- Thời gian xử lý trên mã thật có nhiều candidate, và độ dao động ngoài ba lần đo.
