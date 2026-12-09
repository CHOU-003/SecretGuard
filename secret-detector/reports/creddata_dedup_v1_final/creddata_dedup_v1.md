# Rà soát rò rỉ dữ liệu và đánh giá sau khử trùng lặp

## Quy tắc chuẩn hóa và rà soát

Unicode NFKC; chuẩn hóa CRLF/CR thành LF; bỏ khoảng trắng đầu/cuối; giữ nguyên hoa/thường và khoảng trắng bên trong. Chỉ dùng để so khớp; giữ nguyên văn bản gốc khi tạo feature.

So khớp nội dung dùng khóa chuẩn hóa; văn bản gốc được giữ làm đầu vào mô hình. Mọi nhóm văn bản xuất hiện với cả nhãn 0 và 1 được xem là chưa thể phân xử tự động và loại toàn bộ khỏi cả ba tập, không tự gán lại nhãn.

| Tập gốc | Số dòng | Văn bản duy nhất | Dòng trùng nội bộ | Tỷ lệ trùng | Repo |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 45113 | 28946 | 16167 | 35.84% | 234 |
| val | 11775 | 7690 | 4085 | 34.69% | 50 |
| test | 7438 | 4621 | 2817 | 37.87% | 51 |

### Trùng chéo và nhãn mâu thuẫn

| Cặp tập | Dòng ở tập sau trùng tập trước | Văn bản duy nhất trùng | Dòng cùng văn bản khác nhãn |
| --- | ---: | ---: | ---: |
| train->val | 322 | 133 | 0 |
| train->test | 551 | 200 | 2 |
| val->test | 215 | 31 | 2 |

Có **98 văn bản** xuất hiện với cả hai nhãn, tổng cộng **1392 dòng**. Do nội dung giống nhau không đủ để xác định nhãn đúng trong ngữ cảnh từng repository, toàn bộ các nhóm này bị loại.

### Tập sạch được tạo

Quy trình ưu tiên giữ validation; loại khỏi train mọi văn bản xuất hiện ở validation/test gốc; loại khỏi test văn bản đã xuất hiện trong train gốc hoặc validation; và chỉ giữ một dòng cho mỗi văn bản trong từng tập. Do đó các tập sạch không còn trùng văn bản hoặc repository (giao nội dung/repo cho mọi cặp tập đều bằng 0).

- Loại khỏi train do trùng validation/test: 941 dòng.
- Loại khỏi test do trùng train gốc: 194 văn bản.
- Loại khỏi test do trùng validation: 9 văn bản.
- Loại trùng nội bộ sau khi xử lý nhóm mâu thuẫn: train 14394, validation 4011, test 2747 dòng.

| Tập sạch | Dòng | Repo | Secret | Không secret |
| --- | ---: | ---: | ---: | ---: |
| train | 28564 | 234 | 4756 | 23808 |
| val | 7668 | 50 | 1101 | 6567 |
| test | 4406 | 51 | 859 | 3547 |

## Huấn luyện và đánh giá

Mô hình đối chứng là `creddata_candidate_v3` đã huấn luyện trên dữ liệu chưa khử trùng lặp; mô hình mới `creddata_dedup_v1` được huấn luyện lại trên feature của train sạch bằng cùng luồng cấu hình `train_ml.py`. Không thay model production. Ngưỡng tối đa F1 được chọn trên validation sạch bằng mô hình mới (0.3118), rồi dùng chung cho cả hai mô hình trước khi tính kết quả test. Hai ngưỡng 0,5 và 0,8 được báo cáo riêng như phân tích độ nhạy.

Khoảng tin cậy 95% dùng bootstrap theo repository (1.000 lần, seed 42). Kết quả test chỉ là **phân tích độ nhạy thăm dò**: test CredData đã được xem trong các phân tích trước, nên không phải holdout độc lập.

Model mới được chọn là `XGBoost + isotonic` theo log-loss validation 0.1841, với 31761 candidate train từ 232 repo và 36 feature. Calibration dùng GroupKFold 5 fold theo repository.

| Tập | Mô hình | Ngưỡng / cách đặt | Precision (CI) | Recall (CI) | F1 (CI) | FPR (CI) | PR-AUC (CI) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | `creddata_candidate_v3` | ngưỡng chọn trên val (0.3118) | 58.81% [45.36%; 83.30%] | 70.30% [61.44%; 78.93%] | 64.05% [56.19%; 75.73%] | 8.25% [3.64%; 12.84%] | 67.33% [60.64%; 81.32%] |
| test | `creddata_candidate_v3` | ngưỡng chọn trên val (0.3118) | 77.71% [62.05%; 86.43%] | 78.35% [61.80%; 84.16%] | 78.03% [65.19%; 84.18%] | 5.44% [2.21%; 10.07%] | 83.00% [62.67%; 91.22%] |
| test | `creddata_candidate_v3` | cố định 0.5 (0.5000) | 83.68% [69.93%; 91.35%] | 71.01% [51.56%; 78.19%] | 76.83% [62.02%; 82.71%] | 3.35% [0.94%; 6.63%] | 83.00% [62.67%; 91.22%] |
| test | `creddata_candidate_v3` | cố định 0.8 (0.8000) | 87.14% [69.96%; 95.20%] | 48.89% [23.60%; 60.15%] | 62.64% [36.81%; 73.11%] | 1.75% [0.41%; 3.89%] | 83.00% [62.67%; 91.22%] |
| validation | `creddata_dedup_v1` | ngưỡng chọn trên val (0.3118) | 58.78% [45.44%; 83.50%] | 69.03% [60.06%; 77.85%] | 63.49% [55.89%; 75.17%] | 8.12% [3.48%; 12.81%] | 67.85% [61.22%; 81.67%] |
| test | `creddata_dedup_v1` | ngưỡng chọn trên val (0.3118) | 78.22% [61.93%; 87.13%] | 77.76% [59.91%; 84.43%] | 77.99% [63.87%; 84.81%] | 5.24% [1.94%; 9.90%] | 83.00% [62.79%; 91.03%] |
| test | `creddata_dedup_v1` | cố định 0.5 (0.5000) | 83.45% [68.24%; 91.65%] | 68.68% [47.60%; 76.37%] | 75.35% [59.36%; 81.55%] | 3.30% [0.88%; 6.69%] | 83.00% [62.79%; 91.03%] |
| test | `creddata_dedup_v1` | cố định 0.8 (0.8000) | 88.22% [72.15%; 95.77%] | 44.47% [20.18%; 54.70%] | 59.13% [33.01%; 68.63%] | 1.44% [0.28%; 3.24%] | 83.00% [62.79%; 91.03%] |

Chênh lệch ghép cặp trên test sạch (mô hình mới trừ `creddata_candidate_v3`), cùng ngưỡng validation **0.3118**:

| Chỉ số | Chênh lệch (điểm %) | CI 95% bootstrap theo repository |
| --- | ---: | ---: |
| precision | 0.51% | [-0.88%; 2.21%] |
| recall | -0.58% | [-3.58%; 1.19%] |
| f1 | -0.04% | [-2.00%; 1.14%] |
| fpr | -0.20% | [-0.53%; 0.09%] |
| pr_auc | 0.01% | [-0.69%; 0.89%] |

PR-AUC được tính từ điểm liên tục; các chỉ số còn lại tính tại ngưỡng ghi trong bảng. CI là percentile theo các lần lấy mẫu repository có đủ cả hai nhãn. CI trên validation là có điều kiện theo ngưỡng đã chọn và không hiệu chỉnh cho việc tìm ngưỡng. Tập test giảm từ 7.438 xuống 4.406 dòng sau khi loại trùng/mâu thuẫn và mọi nội dung trùng train/val; không so sánh trực tiếp các chỉ số test con này với kết quả trên toàn bộ test. Kết quả baseline trên test sạch vẫn cần diễn giải thận trọng vì model baseline từng được train trên dữ liệu có trùng lặp; đây không phải phép xác nhận độc lập.

## Bộ dữ liệu độc lập

Trong thư mục dữ liệu cục bộ hiện chỉ có CredData và dữ liệu tổng hợp tự sinh; chưa có bộ dữ liệu độc lập có nhãn và repository nguồn riêng để kiểm tra overlap với CredData. Vì vậy bước xác nhận tổng quát hóa độc lập **chưa thực hiện**. Không dùng dữ liệu tổng hợp thay cho holdout thực tế và không đưa ra kết luận tổng quát hóa từ kết quả test thăm dò.

Model mới được lưu riêng trong `models/experiments/creddata_dedup_v1/` và chưa promote. Tạm chốt ngưỡng F1 tối đa 0,3118 **chỉ cho thí nghiệm**; chưa đưa vào production khi chưa có holdout độc lập. Dữ liệu sạch nằm dưới `data/experiments/` (đã bị gitignore); báo cáo số liệu không chứa văn bản dòng hay giá trị secret.

### Lệnh tái lập

```powershell
python -m src.clean_creddata --tag creddata_dedup_v1
python -m src.train_ml --train-on creddata --tag creddata_dedup_v1 --data-dir data/experiments/creddata_dedup_v1
python -m src.evaluate_dedup_experiment --models creddata_candidate_v3 creddata_dedup_v1 --bootstrap 1000
```
