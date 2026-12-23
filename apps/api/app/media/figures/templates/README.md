# Mẫu TikZ

Mỗi loại hình có một file `<kind>.tex` do dự án viết, kế thừa `_base.tex`.

- Đã có (`PR-PIPE-11`): `function_graph`, `variation_table`
- Đã có (`PR-PIPE-12`): `geometry_2d`, `solid_geometry`, `data_chart`
- Đã có (`PR-PIPE-13`): `force_diagram`, `lens_ray`, `circuit`, `molecule`, `periodic_table`

Mẫu là Jinja2 với dấu riêng: `<< giá trị >>`, `<% lệnh %>`, `<# ghi chú #>`. Mọi chuỗi trong
`<< >>` tự được thoát ký tự; chỉ mã do dự án hoặc SymPy sinh mới bọc bằng `Tex`. AI không viết
LaTeX.

Thêm một loại hình:

1. Viết hàm nhận `Figure`, trả dữ liệu cho mẫu, và khai vào `_BUILDERS` của `renderer.py`.
2. Viết `<kind>.tex`, khai gói riêng ở khối `preamble`, vẽ ở khối `body`.
3. Thêm đủ biến thể vào `samples.py`: ảnh Docker và CI chỉ có những gói mà hình mẫu đã dùng.
