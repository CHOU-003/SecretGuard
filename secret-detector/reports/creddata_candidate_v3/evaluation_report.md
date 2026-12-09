# Báo cáo đánh giá cấp dòng (TEST) — model `creddata_candidate_v3`

**Lưu ý phương pháp:** đây là đánh giá thăm dò sau khi đã xem lỗi của model production trên chính tập test; không phải kết quả độc lập hay xác nhận tổng quát hóa. Model được chọn và ngưỡng được chốt bằng validation, nhưng thay đổi candidate nhắm tới các lỗi test đã biết. Cần holdout mới để xác nhận.

Ngưỡng cảnh báo: 0.8. Điểm của dòng = điểm cao nhất của các candidate trong dòng.

## CredData (test: 7438 dòng, 51 repo, 22.30% là secret)

| Phương pháp | Precision | Recall | F1 | FPR | FP | FN |
|---|---|---|---|---|---|---|
| Regex | 87.46% | 17.66% | 29.39% | 0.73% | 42 | 1366 |
| Regex + Entropy | 65.38% | 1.02% | 2.02% | 0.16% | 9 | 1642 |
| Chỉ trích candidate (không ML) | 25.97% | 97.23% | 40.99% | 79.58% | 4599 | 46 |
| ML (ngưỡng 0.8) | 87.20% | 58.71% | 70.17% | 2.47% | 143 | 685 |

- ROC-AUC = 0.9345, 95% CI [0.8481, 0.9702] (bootstrap theo repo)
- PR-AUC = 0.8469, 95% CI [0.6245, 0.9357] (bootstrap theo repo)
- Recall ML = 58.71%, 95% CI [56.32%, 61.06%] (Wilson)
- FPR ML = 2.47%, 95% CI [2.10%, 2.91%] (Wilson)
- ECE (dòng có candidate) = 0.0392
- Password bỏ sót 140/154; PEM Private Key bỏ sót 2/124.

**Phễu recall** (mất mát nằm ở đâu):

| Dòng secret | Có ≥1 candidate | Bị cảnh báo |
|---|---|---|
| 1659 | 1613 (97.23%) | 974 (58.71%) |

**Quét ngưỡng (ML):**

| Ngưỡng | Precision | Recall | FPR |
|---|---|---|---|
| 0.3 | 77.33% | 82.04% | 6.90% |
| 0.4 | 79.63% | 77.76% | 5.71% |
| 0.5 | 83.57% | 74.50% | 4.20% |
| 0.6 | 84.36% | 71.19% | 3.79% |
| 0.7 | 85.34% | 67.03% | 3.31% |
| 0.8 | 87.20% | 58.71% | 2.47% |
| 0.9 | 88.46% | 49.43% | 1.85% |

**Precision kỳ vọng khi tỉ lệ secret ngoài đời thấp:**

| Tỉ lệ secret | ML | ML (FPR cận trên) | Regex | Regex + Entropy |
|---|---|---|---|---|
| 1% | 19.33% | 16.94% | 19.71% | 6.23% |
| 2% | 32.62% | 29.18% | 33.15% | 11.84% |
| 5% | 55.53% | 51.52% | 56.12% | 25.72% |
| 10% | 72.50% | 69.17% | 72.97% | 42.23% |

**Theo ngữ cảnh đường dẫn (ML):**

| Ngữ cảnh | Số dòng | Tỉ lệ secret | Precision | Recall | FPR |
|---|---|---|---|---|---|
| thư mục test/mẫu | 4295 | 31.20% | 85.43% | 59.93% | 4.64% |
| thư mục khác | 3143 | 10.15% | 96.61% | 53.61% | 0.21% |

**Loại mẫu bị lỗi nhiều nhất (ML):**

| Nhãn | Loại | Số mẫu | Lỗi ML | Lỗi Regex |
|---|---|---|---|---|
| 1 | Password | 154 | 140 | 150 |
| 1 | Secret | 144 | 94 | 128 |
| 1 | UUID | 584 | 81 | 584 |
| 1 | Token | 116 | 73 | 107 |
| 0 | UUID | 177 | 71 | 0 |
| 1 | AWS Client ID | 106 | 54 | 0 |
| 1 | Auth | 65 | 53 | 65 |
| 1 | Key | 53 | 45 | 53 |
| 0 | Key:UUID | 18 | 18 | 0 |
| 0 | UUID:Key | 19 | 18 | 0 |
| 1 | JSON Web Token | 15 | 15 | 15 |
| 1 | OTP / 2FA Secret | 16 | 15 | 16 |

