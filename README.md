# Dự báo phụ tải điện Đức trong 24 giờ

Dự báo công suất phụ tải theo giờ (MW) cho ngày kế tiếp. Bản lưu có 50.400 giờ liên tiếp từ 01/01/2015 đến 30/09/2020. Nguồn là ENTSO-E Transparency Platform qua [Open Power System Data, bản 2020-10-06](https://data.open-power-system-data.org/time_series/2020-10-06). Dùng cột DE_load_actual_entsoe_transparency. [Tài liệu nguồn và truy vấn tải](data/SOURCE.md).

## Kết quả

| Phương pháp | MAE năm 2019 (MW) | MAE kiểm tra 2020 (MW) | RMSE kiểm tra 2020 (MW) |
|---|---:|---:|---:|
| Gradient Boosting | **1.389** | **1.501** | **2.217** |
| Ridge | 2.137 | 1.952 | 2.887 |
| Cùng giờ tuần trước | 2.558 | 2.227 | 3.778 |
| Cùng giờ hôm trước | 4.558 | 4.049 | 6.162 |

Trong 274 ngày kiểm tra từ tháng 1 đến tháng 9/2020, Gradient Boosting giảm MAE khoảng 32,6% so với cùng giờ tuần trước. WMAPE bằng 2,83%. Phụ tải trung bình trong bản lưu khoảng 58,5 GW vào ngày thường và 47,9 GW vào cuối tuần, tính theo giờ Berlin.

[Biểu đồ](reports/forecast.png) · [Dự báo 24 giờ](reports/forecast.csv) · [Sai số theo giờ dự báo](reports/test_by_lead.csv)

## Cách làm

1. Dùng UTC để có đúng 24 giờ mỗi ngày. Mã hóa giờ trong ngày, thứ trong tuần và chu kỳ năm theo múi giờ Europe/Berlin để mô hình học lịch sinh hoạt địa phương.
2. Tạo độ trễ 24, 48, 72, 168, 336 giờ và trung bình của ngày UTC trước đó. Ví dụ, để dự báo 18:00 UTC thứ Hai vào đầu ngày thứ Hai, độ trễ 24 giờ lấy 18:00 Chủ nhật và độ trễ 168 giờ lấy 18:00 thứ Hai tuần trước. Hai giá trị đều đã có ở mốc dự báo.
3. Huấn luyện trên 2015–2018, bỏ 14 ngày đầu để đủ độ trễ. Chọn phương pháp bằng MAE trên năm 2019. Huấn luyện lại với lịch sử đến hết năm 2019 rồi đánh giá trên 01–09/2020. Trọng số mô hình giữ cố định trong từng giai đoạn đánh giá. Dữ liệu quan sát từ ngày trước được bổ sung vào đầu vào khi chuyển sang mốc dự báo tiếp theo.
4. Sau khi đánh giá, dùng cả bản lưu để khớp lại mô hình đã chọn. Dự báo hồi cứu 24 giờ từ 00:00 UTC ngày 01/10/2020. Kết quả dao động từ 43,1 đến 65,7 GW, cao nhất lúc 09:00 UTC.

Hai đường cơ sở dùng độ trễ 24 và 168 giờ. Ridge ước lượng quan hệ tuyến tính và phạt tổng bình phương hệ số để giảm ảnh hưởng của các biến có tương quan cao. Gradient Boosting thêm từng cây để hiệu chỉnh sai số còn lại, giúp biểu diễn tương tác như chênh lệch giữa 18:00 ngày thường và 18:00 cuối tuần.

Với sai số từng giờ bằng dự báo trừ thực tế, MAE là trung bình trị tuyệt đối, RMSE là căn bậc hai của trung bình bình phương, WMAPE là tổng trị tuyệt đối sai số chia tổng phụ tải thực tế. Chẳng hạn, nếu hai giờ thực tế là 50 và 60 GW, dự báo là 52 và 57 GW thì MAE bằng 2,5 GW, RMSE khoảng 2,55 GW và WMAPE bằng 5/110 ≈ 4,55%.

Bản này dùng lịch và lịch sử phụ tải. Hệ số ngày lễ và nhiệt độ dự báo có thể giúp giải thích thêm sai số tại các ngày đặc biệt. Kết quả là dự báo điểm trên dữ liệu lịch sử Đức.

## Chạy lại bằng PowerShell

Dùng Python 3.12 trong thư mục dự án. Lệnh prepare_data.py tải bản OPSD chính thức và tạo data/germany_load.csv trên máy. Repo chứa biểu đồ, dự báo 24 giờ và bảng sai số tổng hợp.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare_data.py
.\.venv\Scripts\python.exe forecast.py
~~~

Chạy prepare_data.py để dựng lại tệp rút gọn từ bảng nguồn. Nếu chưa có bản tải cục bộ, script tải bảng OPSD gốc, khoảng 130 MB.
