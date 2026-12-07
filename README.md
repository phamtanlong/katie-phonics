# Katie Phonics – Đánh vần tiếng Anh

Sách Phonics đánh vần tiếng Anh cho trẻ em Việt Nam: **161 bài, mỗi trang một âm**, mỗi bài 12–16 từ ví dụ trên web (6 từ ở bản in) có emoji, phiên âm IPA, nghĩa tiếng Việt và một câu đọc thử.

📖 **Đọc sách: <https://phamtanlong.github.io/katie-phonics/>**

- Mọi nút điều hướng nằm ở thanh trên cùng; sang trang bằng ◀ ▶, phím ← →, hoặc vuốt ngang trên điện thoại; kéo lên xuống để xem hết các từ.
- Bấm vào từ 🔊 để nghe đọc giọng Mỹ.
- Dùng được khi không có mạng; thêm vào màn hình chính để dùng như ứng dụng.
- Bản in PDF khổ A5, in 2 mặt: tải ở [GitHub Releases](https://github.com/phamtanlong/katie-phonics/releases/tag/ban-in).

## Nội dung

| Tập | Chủ đề |
|-----|--------|
| 1 | 26 chữ cái |
| 2 | Nguyên âm ngắn & họ vần |
| 3 | Phụ âm ghép · Phụ âm hỗn hợp · Cụm phụ âm cuối |
| 4 | Chữ E câm · Hai nguyên âm · Nguyên âm uốn lưỡi |
| 5 | Nguyên âm + R · Phụ âm biến hoá |
| 6 | Đuôi từ & âm tiết · Từ phá luật · Phụ lục |

## Dựng sách

Cần Python 3, Google Chrome (dùng để kiểm tra tràn trang và xuất PDF), và:

```sh
pip install pymupdf edge-tts
```

```sh
python3 build.py            # dựng mọi phiên bản
python3 build.py 2mat web   # chỉ một/vài phiên bản: mau | in | 2mat | web
python3 build.py --check    # chỉ kiểm tra dữ liệu + tràn trang, không xuất PDF
python3 build.py phathanh   # đưa PDF in 2 mặt (out/) lên GitHub Releases (cần gh)
```

| Phiên bản | Mô tả | Kết quả |
|-----------|-------|---------|
| `mau` | Bản màu, 2 quyển | `out/*.pdf` |
| `in` | Bản in tiết kiệm mực, 2 quyển | `out/*.pdf` |
| `2mat` | Bản in 2 mặt, 6 tập ≤ 26 tờ, lề gáy đối xứng | `out/*.pdf` |
| `web` | Sách trên web, 6 tập, 12–16 từ mỗi bài, có phát âm | `docs/` (GitHub Pages) |

Thư mục `docs/` được dựng tự động – sửa `build.py`, `web/` hoặc `data/` rồi dựng lại, không sửa tay.

## Cấu trúc

| Đường dẫn | Nội dung |
|-----------|----------|
| `data/*.txt` | Nội dung sách (các phần, quy tắc, bài, bảng) |
| `build.py` | Đọc dữ liệu → HTML → PDF / trang web |
| `tts.py` | Tạo file phát âm (Microsoft Edge TTS, giọng Jenny) vào `audio/` |
| `style*.css` | Giao diện từng phiên bản |
| `web/` | Trình xem sách, service worker, biểu tượng |
| `fonts/` | Phông chữ Baloo 2, Nunito, Noto Sans |

## Định dạng dữ liệu

```text
@part 1 | 26 chữ cái | Mỗi chữ cái có một tên và một âm | green

@rule Tên chữ và âm của chữ
Đoạn giải thích…
* Gạch đầu dòng
= Ví dụ
@end

## Aa | /æ/ | Âm a bẹt | Cách đọc | 🍎
- 🍎 | [a]pple | /ˈæpl/ | quả táo
# … đủ 6 dòng "- " (in ở mọi bản): emoji | từ | IPA | nghĩa (dòng bắt đầu bằng một dấu # là ghi chú)
+ 🎭 | [a]ctor | /ˈæktə(r)/ | diễn viên
# … thêm dòng "+ " chỉ hiện trên web, cho đủ 12–16 từ mỗi bài
! Mẹo ghi nhớ
> An {ant} is on the {apple}. = Một con kiến ở trên quả táo.
```

- `[..]` tô đỏ chữ cái mang âm của bài; `{..}` đánh dấu từ trong câu đọc thử.
- Một từ trùng chữ viết ở nhiều bài phải cùng IPA (dùng chung một file phát âm).
- Màu phần: `green`, `orange`, `pink`, `purple`, `blue`, `teal`, `red`.
- `@table Tiêu đề` … `@end`: bảng 1–14 dòng, mỗi dòng 3 trường ngăn bởi `|`.
