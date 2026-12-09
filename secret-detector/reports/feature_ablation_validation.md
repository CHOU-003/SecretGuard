# Ablation Regex, entropy và ML (CredData validation)

## Mục tiêu

Đánh giá pipeline kết hợp bằng cách so sánh các baseline riêng lẻ và ablation feature của mô hình. Đây là validation-only; không chạy trên test.

## Thiết lập

- Validation CredData: 11.775 dòng, 50 repository, 1.873 dòng secret.
- Train: 48.116 candidate đã gán nhãn; validation runtime chấm 14.911 candidate.
- Mô hình cố định: XGBoost + isotonic; cùng seed, GroupKFold 5 fold theo repository.
- Giữ nguyên candidate extractor trong mọi biến thể; chỉ bỏ feature khỏi ML. Metadata Regex gồm `regex_type_*` và `source_regex` (7 cột); entropy là một feature.
- Dùng ngưỡng đã định trước 0,5 (cảnh báo) và 0,8 (chặn). CI của chênh lệch F1 tính bằng paired bootstrap theo repository, 1.000 lần, seed 42.

## Kết quả ablation

| Biến thể | Số feature | Precision / Recall / F1 / FPR @ 0,5 | Precision / Recall / F1 / FPR @ 0,8 | ROC-AUC / PR-AUC |
| --- | ---: | --- | --- | --- |
| Đủ feature | 36 | 65,57% / 61,93% / 63,70% / 6,15% | 74,01% / 44,10% / 55,27% / 2,93% | 0,8760 / 0,6937 |
| Bỏ entropy | 35 | 66,00% / 58,04% / 61,76% / 5,66% | 74,46% / 42,50% / 54,11% / 2,76% | 0,8745 / 0,6916 |
| Bỏ metadata Regex | 29 | 66,08% / 62,09% / 64,02% / 6,03% | 65,85% / 43,14% / 52,13% / 4,23% | 0,8717 / 0,6752 |
| Bỏ entropy và metadata Regex | 28 | 65,17% / 57,93% / 61,33% / 5,86% | 74,00% / 41,64% / 53,30% / 2,77% | 0,8752 / 0,6844 |

Chênh lệch F1 (đủ feature trừ ablation), điểm phần trăm:

| Đối chiếu | @ 0,5 (CI 95%) | @ 0,8 (CI 95%) |
| --- | --- | --- |
| Bỏ entropy | +1,94 [+0,07; +5,05] | +1,16 [−0,75; +3,71] |
| Bỏ metadata Regex | −0,32 [−2,31; +1,44] | +3,14 [−0,24; +5,62] |
| Bỏ cả hai | +2,37 [+0,28; +5,36] | +1,97 [−0,01; +4,47] |

## So sánh baseline

| Phương pháp | Precision | Recall | F1 | FPR |
| --- | ---: | ---: | ---: | ---: |
| Regex | 75,31% | 9,77% | 17,30% | 0,61% |
| Regex + entropy (luật) | 88,00% | 3,52% | 6,78% | 0,09% |
| Chỉ trích candidate | 17,15% | 92,95% | 28,96% | 84,91% |
| ML đủ feature, ngưỡng 0,5 | 65,57% | 61,93% | 63,70% | 6,15% |
| ML đủ feature, ngưỡng 0,8 | 74,01% | 44,10% | 55,27% | 2,93% |

Pipeline đầy đủ có F1 cao hơn cả ba baseline tại hai ngưỡng; paired repo-bootstrap CI 95% của chênh lệch đều lớn hơn 0. Kết quả ủng hộ hiệu quả của phối hợp candidate extraction, feature và ML trên validation này. Ablation cho thấy entropy có cải thiện nhỏ ở mức cảnh báo; lợi ích riêng của metadata Regex chưa rõ ràng theo CI, và không có ablation riêng nào chứng minh đóng góp ổn định ở mức chặn.

**Giới hạn:** Regex vẫn tham gia sinh candidate ở cả bốn biến thể ML; phép ablation chỉ loại các feature metadata Regex, không loại Regex khỏi candidate extraction. Đây là kết quả validation đã được dùng trong phát triển, không phải đánh giá độc lập trên test.

Tái lập bằng `python -m src.ablation_experiment` từ thư mục `secret-detector`. Kết quả chi tiết/CI: `feature_ablation_validation.json`.
