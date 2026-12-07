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

PEM được cải thiện rõ nhưng password vẫn là hạn chế lớn: model mới vẫn bỏ sót 90,9% mẫu Password ở ngưỡng 0,8. Đánh giá validation độc lập với test cho `creddata_candidate_v3` tại ngưỡng này đạt precision 74,01%, recall 44,10%, F1 55,27%, FPR 2,93%; 48/387 Password và 35/42 PEM được phát hiện. Hạ ngưỡng xuống 0,5 trên validation tăng recall lên 61,93% nhưng FPR cũng tăng lên 6,15%, nên không tự động thay ngưỡng chặn.

Nguyên nhân đã xác nhận trong luồng dữ liệu/code:

- CredData chỉ giữ dòng đầu của mẫu nhiều dòng, đặt `multiline=1` và để `value` rỗng. Trước sửa, `build_features.py` bỏ qua các dòng secret không định vị được value; vì vậy các PEM nhiều dòng không tạo nhãn dương cho mô hình. Ngoài ra, regex PEM cần nhận dạng đúng header `BEGIN ... PRIVATE KEY`.
- Bản sửa dùng header PEM làm candidate dương khi metadata cho biết đó là PEM nhiều dòng. Runtime vẫn chấm từng dòng và nhận diện header; chưa ghép toàn bộ khối PEM thành một candidate nhiều dòng.
- Password có nhiều dạng ngữ cảnh và giá trị ngắn/tùy ý. Bổ sung trích xuất cho đối số CLI, lời gọi credential, giá trị mặc định từ biến môi trường và cú pháp SQL đã tăng độ phủ validation từ 314/387 lên 367/387; số phát hiện ở ngưỡng 0,8 tăng từ 15/387 lên 48/387, nhưng kết quả test cho thấy vấn đề chưa được giải quyết.

Các báo cáo chi tiết nằm ở `secret-detector/reports/creddata_candidate_v3/` và `secret-detector/reports/creddata_candidate_v3_val/`. Model này vẫn là thí nghiệm, chưa được thay vào production.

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

Các số Gitleaks 61,71 s / 403,46 s và TruffleHog 2,07 s / 9,96 s trước đây không được dùng để xếp hạng: các công cụ không quét cùng tập file hoặc cùng cấu hình loại trừ, đặc biệt ở lần B. Cần đo lại trên bản clone sạch với danh sách file đầu vào giống nhau. Khác biệt Go/Python có thể ảnh hưởng chi phí khởi động, nhưng không đủ để giải thích hay kết luận từ các số không đồng nhất này.

Model card ghi mô hình được lưu bằng scikit-learn 1.9.0; môi trường đo kiểm tra lại cũng dùng 1.9.0. `requirements.txt` được ghim đúng phiên bản này để tránh cảnh báo `InconsistentVersionWarning` như ở lần đo cũ.

## 11. Tái lập

Xem mục "Tái lập thực nghiệm" trong [README](../README.md). Mỗi mô hình có `models/experiments/<tên>/model_card.json` (thời điểm huấn luyện, số mẫu, tỉ lệ lớp, chỉ số validation, các feature quan trọng, định nghĩa nhãn); scikit-learn được ghim trong `secret-detector/requirements.txt` theo phiên bản dùng để lưu mô hình.

## 12. Các yếu tố có thể ảnh hưởng đến tính hợp lệ

### Về cách đánh giá

- Validation đã dùng nhiều lần (thiết kế feature, chọn mô hình, chọn ngưỡng) nên có thể lạc quan. Test ban đầu được đo với production; sau khi xem lỗi Password/PEM, các sửa đổi được thiết kế để xử lý chính các nhóm lỗi này. Lần chạy `creddata_candidate_v3` do đó chỉ là exploratory; không dùng nó để khẳng định mô hình tổng quát hóa độc lập. Cần một holdout mới để xác nhận.
- Validation và test khác nhau về phân phối: tỉ lệ secret là 15,9% và 22,3%; tỉ lệ dòng thuộc thư mục test và mẫu là 27,4% (3.220/11.775) và 57,7% (4.295/7.438). Precision và F1 phụ thuộc tỉ lệ secret nên không so trực tiếp giữa hai tập; recall và FPR so sánh được tốt hơn, nhưng cũng bị ảnh hưởng bởi tỉ lệ dòng thuộc thư mục test và mẫu.
- Độ không đồng đều giữa các repo làm khoảng tin cậy rộng (test: ROC-AUC 0,80 đến 0,91; PR-AUC 0,56 đến 0,85 với 51 repo). Ở mức chặn, chênh lệch F1 so với Regex và Gitleaks có khoảng tin cậy chứa 0 nên chưa kết luận được.

### Về tính công bằng của so sánh

- So sánh thiên về pipeline: mô hình huấn luyện trên chính phân phối CredData, còn Gitleaks và TruffleHog thì không.
- TruffleHog bị thiệt do thiết lập đo: tắt xác minh bằng API và chỉ thấy một dòng thay vì cả file.
- Chỉ một dòng ngữ cảnh: cả pipeline và các công cụ đối chứng chỉ thấy từng dòng. Điều này đặc biệt bất lợi với khóa nhiều dòng như PEM.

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
