<!-- Sinh tự động bởi filter.py từ stats.json. Không sửa tay. -->
**Model:** gpt-5-nano · **40 task × k=6** = 240 lượt · giữ **141**, loại **99**

**Pass rate chung:** 141/240 = 59%

| Độ khó | Pass rate | Số task | Luôn PASS | Luôn FAIL | Có cả hai |
|---|---|---|---|---|---|
| 1 lỗi | 63/84 = 75% | 14 | 7 | 1 | 6 |
| 2 lỗi | 25/60 = 42% | 10 | 3 | 4 | 3 |
| 3 lỗi | 53/96 = 55% | 16 | 5 | 2 | 9 |

| Loại lỗi | Pass rate các lượt có loại lỗi này | Tỉ lệ sửa đúng từng lỗi¹ |
|---|---|---|
| `tone` | 64/90 = 71% | 99/102 = 97% |
| `sx` | 23/48 = 48% | 25/46 = 54% |
| `chtr` | 26/54 = 48% | 47/52 = 90% |
| `nl` | 13/30 = 43% | 15/23 = 65% |
| `dgir` | 8/24 = 33% | 8/24 = 33% |
| `final` | 61/120 = 51% | 76/119 = 64% |
| `nodiac` | 43/72 = 60% | 77/83 = 93% |

¹ Chỉ tính trên các lượt có cùng số token với câu gốc; một lượt nhiều lỗi được đếm cho mọi loại lỗi nó chứa.

**Theo task:** luôn PASS 15 · luôn FAIL 7 · có cả PASS lẫn FAIL 18

| Lý do loại | Số lượt |
|---|---|
| `missed` | 71 |
| `length_mismatch` | 19 |
| `unchanged` | 8 |
| `overedit` | 2 |

### Ví dụ

**Giữ** · `t0000` · 2 lỗi ['tone', 'final']
- Câu lỗi: Học sinh xếp hãng ngay ngắn trướt khi vào lớp.
- Output: 'Học sinh xếp hàng ngay ngắn trước khi vào lớp.'

**Giữ** · `t0002` · 1 lỗi ['dgir']
- Câu lỗi: Nhà máy sản xuất này giất hiện đại và sạch sẽ.
- Output: 'Nhà máy sản xuất này rất hiện đại và sạch sẽ.'

**Loại** · `t0001` · lý do `unchanged`
- Câu lỗi: Chiết cầu mới giúp người dân đi lại thuận tiện hơn.
- Câu gốc: Chiếc cầu mới giúp người dân đi lại thuận tiện hơn.
- Output: 'Chiết cầu mới giúp người dân đi lại thuận tiện hơn.'

**Loại** · `t0002` · lý do `missed:giản->rất`
- Câu lỗi: Nhà máy sản xuất này giất hiện đại và sạch sẽ.
- Câu gốc: Nhà máy sản xuất này rất hiện đại và sạch sẽ.
- Output: 'Nhà máy sản xuất này giản hiện đại và sạch sẽ.'
