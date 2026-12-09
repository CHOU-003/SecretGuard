# Báo cáo đánh giá cấp dòng (VALIDATION) — model `creddata_candidate_v3`

Ngưỡng cảnh báo: 0.8. Điểm của dòng = điểm cao nhất của các candidate trong dòng.

## CredData (validation: 11775 dòng, 50 repo, 15.91% là secret)

| Phương pháp | Precision | Recall | F1 | FPR | FP | FN |
|---|---|---|---|---|---|---|
| Regex | 75.31% | 9.77% | 17.30% | 0.61% | 60 | 1690 |
| Regex + Entropy | 88.00% | 3.52% | 6.78% | 0.09% | 9 | 1807 |
| Chỉ trích candidate (không ML) | 17.15% | 92.95% | 28.96% | 84.91% | 8408 | 132 |
| ML (ngưỡng 0.8) | 74.01% | 44.10% | 55.27% | 2.93% | 290 | 1047 |

- ROC-AUC = 0.8760, 95% CI [0.8411, 0.9136] (bootstrap theo repo)
- PR-AUC = 0.6937, 95% CI [0.6257, 0.8491] (bootstrap theo repo)
- Recall ML = 44.10%, 95% CI [41.87%, 46.36%] (Wilson)
- FPR ML = 2.93%, 95% CI [2.61%, 3.28%] (Wilson)
- ECE (dòng có candidate) = 0.0517

**Phễu recall** (mất mát nằm ở đâu):

| Dòng secret | Có ≥1 candidate | Bị cảnh báo |
|---|---|---|
| 1873 | 1741 (92.95%) | 826 (44.10%) |

**Quét ngưỡng (ML):**

| Ngưỡng | Precision | Recall | FPR |
|---|---|---|---|
| 0.3 | 62.43% | 71.60% | 8.15% |
| 0.4 | 65.08% | 68.45% | 6.95% |
| 0.5 | 65.57% | 61.93% | 6.15% |
| 0.6 | 64.94% | 56.38% | 5.76% |
| 0.7 | 64.39% | 50.40% | 5.27% |
| 0.8 | 74.01% | 44.10% | 2.93% |
| 0.9 | 85.34% | 26.43% | 0.86% |

**Precision kỳ vọng khi tỉ lệ secret ngoài đời thấp:**

| Tỉ lệ secret | ML | ML (FPR cận trên) | Regex | Regex + Entropy |
|---|---|---|---|---|
| 1% | 13.20% | 11.96% | 14.01% | 28.14% |
| 2% | 23.51% | 21.53% | 24.76% | 44.17% |
| 5% | 44.21% | 41.44% | 45.91% | 67.11% |
| 10% | 62.59% | 59.91% | 64.18% | 81.16% |

**Theo ngữ cảnh đường dẫn (ML):**

| Ngữ cảnh | Số dòng | Tỉ lệ secret | Precision | Recall | FPR |
|---|---|---|---|---|---|
| thư mục test/mẫu | 3220 | 35.40% | 87.26% | 39.65% | 3.17% |
| thư mục khác | 8555 | 8.57% | 62.54% | 51.02% | 2.86% |

**Loại mẫu bị lỗi nhiều nhất (ML):**

| Nhãn | Loại | Số mẫu | Lỗi ML | Lỗi Regex |
|---|---|---|---|---|
| 1 | Password | 387 | 339 | 377 |
| 0 | UUID | 1386 | 170 | 0 |
| 1 | NTLM Token:Bearer Authorization:Auth | 104 | 104 | 104 |
| 1 | UUID | 312 | 97 | 312 |
| 1 | URL Credentials | 100 | 93 | 100 |
| 1 | Key | 158 | 54 | 158 |
| 1 | JWK | 76 | 47 | 76 |
| 1 | JSON Web Token | 35 | 32 | 35 |
| 0 | Key | 2451 | 29 | 1 |
| 1 | Token | 81 | 26 | 65 |
| 1 | Secret | 45 | 23 | 26 |
| 0 | Password | 2483 | 22 | 10 |

