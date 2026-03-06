# 🎬 Phân Tích Source Code: MovieLens Mining Group Project

## Tổng Quan

Đây là project **khai phá dữ liệu (Data Mining)** áp dụng lên tập dữ liệu **MovieLens** (dữ liệu đánh giá phim) với mục tiêu tìm kiếm **luật kết hợp (association rules)** từ hành vi người dùng — cụ thể là phân tích nhóm thể loại phim mà người dùng thường xem cùng nhau (giống như "Market Basket Analysis" nhưng cho phim).

**Tác giả:** Nguyen Sy Hung (2026)  
**Website:** [movielens-data-mining.web.app](https://movielens-data-mining.web.app/)

---

## Kiến Trúc Tổng Thể

```
movielens-mining-group-project/
├── preprocessing/               ← Toàn bộ pipeline xử lý dữ liệu
│   ├── core/                    ← 15 module Python cốt lõi
│   └── scripts/                 ← 2 script chạy pipeline
├── story-module-b1/             ← Module phân tích chính (Story B.1)
│   ├── B1_Story_Module.ipynb    ← Jupyter Notebook khai phá luật kết hợp
│   └── story_b1_demo_app/       ← App demo kết quả
└── requirements.txt
```

---

## Luồng Pipeline (5 Pha Xử Lý)

```mermaid
graph TD
    A[CSV thô từ MovieLens] -->|build_raw_staging.py| B[Raw Staging Parquet]
    B -->|Phase 2| C[Clean Tables]
    C -->|Phase 3| D[Train / Test Split]
    D -->|Phase 4| E[Features + Transactions]
    E -->|Phase 4.5| F[Reduced Transactions]
    F -->|Phase 5| G[Audit Report]
    F -->|Story B.1 Notebook| H[Association Rules]
```

---

## Chi Tiết Từng Task / Module

### 📁 `preprocessing/scripts/` — Entrypoints Chạy Pipeline

#### `build_raw_staging.py` — **Task 0: Chuyển CSV → Parquet**
- **Nhiệm vụ:** Đọc các file CSV gốc của MovieLens (`movies.csv`, `ratings.csv`, `tags.csv`, `links.csv`, `genome-*.csv`) và lưu lại dưới dạng **Parquet** trong thư mục `data/raw_staging/`.
- **Tại sao cần?** Parquet nhanh hơn CSV rất nhiều khi đọc trong các bước sau.
- **Output:** `movies_raw.parquet`, `ratings_raw.parquet`, `tags_raw.parquet`, v.v.

#### `build_processed.py` — **Task Chạy Toàn Bộ Pipeline**
- **Nhiệm vụ:** Gọi hàm `run_pipeline()` trong `pipeline.py` với các tham số cấu hình để chạy cả 5 pha xử lý.

---

### 📁 `preprocessing/core/` — 15 Modules Cốt Lõi

#### `config.py` — **Cấu Hình Pipeline**
Định nghĩa class `PipelineConfig` (frozen dataclass) chứa **toàn bộ tham số** điều chỉnh pipeline:

| Tham số | Giá trị mặc định | Ý nghĩa |
|---|---|---|
| `test_frac` | `0.1` | 10% cuối timeline dùng cho tập test |
| `split_policy` | `"global"` | Cắt theo mốc thời gian toàn cục |
| `like_threshold` | `4.0` | Điểm ≥ 4.0 mới tính là "thích" phim |
| `min_tag_freq` | `10` | Tag phải xuất hiện ≥ 10 lần mới giữ |
| `reduction_token_families` | `("genre","movie","tag")` | Loại token đưa vào basket |
| `reduction_min_token_df` | `5` | Token phải xuất hiện trong ≥ 5 basket |
| `reduction_top_k_movies` | `5000` | Giữ top 5000 movie phổ biến nhất |
| `reduction_top_k_tags` | `500` | Giữ top 500 tag phổ biến nhất |

#### `paths.py` — **Quản Lý Đường Dẫn**
- Tạo cấu trúc thư mục cho mỗi lần chạy pipeline (`run_YYYYMMDD_HHMMSS_mmm/`)
- Mỗi run có thư mục `tables/` (lưu data) và `reports/` (lưu báo cáo JSON/log)

---

### 🔵 Phase 2: Clean + Normalize + Validate

#### `ingest.py` — **Đọc Dữ Liệu Thô**
- Đọc các file CSV/Parquet với schema validation nghiêm ngặt
- Kiểm tra cột bắt buộc có tồn tại không trước khi tiếp tục
- Hỗ trợ: `movies`, `ratings`, `tags`, `links`, `genome-tags`, `genome-scores`

#### `clean.py` — **Làm Sạch Dữ Liệu (Phase 2)**
4 phép biến đổi chính:

| Hàm | Xử lý |
|---|---|
| `clean_movies()` | Tách năm từ tên phim `"Toy Story (1995)"` → `year=1995`, Split genres `"Action\|Sci-Fi"` → `["Action","Sci-Fi"]` |
| `clean_ratings()` | Chuyển Unix timestamp → datetime UTC |
| `clean_tags()` | Lowercase + chuẩn hóa khoảng trắng tag, loại bỏ tag rỗng |
| `clean_links()` | Chuẩn hóa kiểu dữ liệu |

#### `validate.py` — **Kiểm Tra Chất Lượng (Phase 2)**
Hai loại gate:
- 🔴 **Hard gate** (lỗi → dừng pipeline): `userId`/`movieId` null, duplicate `movieId`, rating ngoài [0.5, 5.0], join coverage < 95%
- 🟡 **Soft gate** (cảnh báo, không dừng): Rating không đúng thang chuẩn MovieLens, tag bị trùng

---

### 🟢 Phase 3: Temporal Split (Train/Test)

#### `split.py` — **Cắt Dữ Liệu Theo Thời Gian (Phase 3)**

> [!IMPORTANT]
> Pipeline **KHÔNG** chia ngẫu nhiên train/test. Thay vào đó dùng **thời gian** để tránh data leakage.

2 chiến lược:
- **`global_time_split`**: Tìm mốc thời gian (mặc định 90% đầu = train, 10% cuối = test). Tất cả rating trước mốc → train, sau mốc → test.
- **`per_user_time_split`**: Mỗi người dùng có mốc riêng, 90% rating cũ nhất của mỗi user → train.

**Kiểm tra sau khi split:**
- ✅ Không có temporal paradox (train không được mới hơn test)
- ✅ Không có dữ liệu bị trùng lặp giữa train và test
- 📊 Thống kê cold-start (user/phim mới xuất hiện trong test nhưng không có trong train)
- 📊 KL Divergence để check phân phối rating train vs test có tương đồng không

---

### 🟣 Phase 4: Feature Engineering + Transactions

#### `features_user.py` — **Đặc Trưng Người Dùng**
Xây dựng bảng đặc trưng cho từng user từ dữ liệu **train only**:
- Tổng số rating, trung bình, độ lệch chuẩn
- Danh sách thể loại phim yêu thích
- Thống kê tag đã dùng

#### `features_movie.py` — **Đặc Trưng Phim**
Xây dựng bảng đặc trưng cho từng phim:
- `n_ratings`, `rating_mean`, `rating_std`, `rating_min`, `rating_max`
- `rating_entropy`: Độ phân tán ý kiến (entropy cao = ý kiến chia rẽ)
- `polarization_score = rating_std × (1 - entropy)`: Chỉ số "phim gây tranh cãi"
- Binary flags cho từng thể loại: `genre_flag__action`, `genre_flag__comedy`, v.v.
- Top 3 tags phổ biến nhất của phim

#### `transactions.py` — **Xây Dựng Transactions (Giỏ Hàng)**

> [!NOTE]
> Đây là bước chuẩn bị dữ liệu cho **Market Basket Analysis**.

Mỗi user → 1 "giỏ hàng" chứa các **token** từ những phim họ thích (rating ≥ 4.0):

```
User 42 → {
  "movie:1",        ← Toy Story
  "movie:50",       ← The Usual Suspects  
  "genre:action",   ← Thể loại Action
  "genre:drama",    ← Thể loại Drama
  "tag:classic",    ← Tag người dùng gắn
  ...
}
```

**3 loại token** được tạo ra:
- `movie:ID` — phim cụ thể
- `genre:tên` — thể loại phim
- `tag:từ_khóa` — nhãn/tag

---

### 🔷 Phase 4.5: Reduction (Thu Gọn Transaction)

#### `reduce.py` — **Thu Gọn Vocabulary (Phase 4.5)**

Trước khi khai phá, cần giảm kích thước dữ liệu để thuật toán chạy được:

7 bước giảm theo thứ tự:
1. **Family filter**: Chỉ giữ token thuộc họ cho phép (genre/movie/tag)
2. **Min document frequency**: Loại token xuất hiện trong < 5 baskets
3. **Top-K movies**: Chỉ giữ 5000 phim phổ biến nhất
4. **Top-K tags**: Chỉ giữ 500 tag phổ biến nhất
5. **Min items per basket**: Loại basket có < 2 items (singleton vô dụng)
6. **Max items per basket**: Giới hạn kích thước basket (genre ưu tiên > movie > tag)
7. **Sample** (tùy chọn): Lấy mẫu % basket cho môi trường dev

**Output:** `transactions_train_reduced.parquet` + `token_stats.parquet` + `reduction_manifest.json`

---

### 🔴 Phase 5: Audit Report

#### `audit.py` — **Kiểm Toán Toàn Bộ Pipeline (Phase 5)**

Tổng hợp kết quả từ tất cả các pha và tạo báo cáo cuối:

4 cổng kiểm tra (gates):
| Gate | Điều kiện Pass |
|---|---|
| `data_integrity_ok` | Không có null ID, không duplicate, join coverage ≥ 95% |
| `split_sanity_ok` | Temporal ordering đúng + không overlap |
| `feature_coverage_ok` | User/movie feature coverage ≥ 99% |
| `method_readiness_ok` | Có transaction data và train data |

---

### 🔬 Story B.1: Khai Phá Luật Kết Hợp

#### `story-module-b1/B1_Story_Module.ipynb` — **Notebook Phân Tích Chính**

Đây là trái tim của project. Notebook thực hiện:
1. **Nạp** `transactions_train_reduced.parquet` từ preprocessing pipeline
2. **Frequent Itemset Mining**: Tìm các tập items xuất hiện thường xuyên cùng nhau (tập trung pair - cặp 2 items)
3. **Association Rule Generation**: Sinh luật dạng `{genre:action} → {genre:adventure}` với ngưỡng support/confidence
4. **Quality Filtering**: Lọc luật theo lift, conviction loại bỏ luật yếu
5. **Popularity Bias Diagnostics**: Phát hiện luật chỉ mạnh vì phim/thể loại đó quá phổ biến
6. **Decoded Output**: Chuyển token ngược lại thành tên thể loại/phim để đọc được

**Kết quả:** Tìm ra các mẫu như *"Người thích phim Action thường cũng thích Sci-Fi"*

#### `story_b1_demo_app/app.py` — **App Demo (~30KB)**
App nhỏ để trực quan hóa và khám phá kết quả association rules từ notebook.

---

## Tóm Tắt Flow Dữ Liệu

```
MovieLens CSV
    ↓ [ingest] Đọc + validate schema
Raw DataFrames
    ↓ [clean] Chuẩn hóa, trích xuất năm, split genre
Clean Tables (Parquet)
    ↓ [validate] Hard/soft gates
Validated Tables
    ↓ [split] Cắt 90/10 theo thời gian (chống leakage)
Train + Test Interactions
    ↓ [features] Tính đặc trưng user/movie
    ↓ [transactions] Mỗi user → 1 giỏ hàng token
    ↓ [reduce] Cắt bỏ token hiếm, giữ top-K
Reduced Transactions (input cho B.1)
    ↓ [B1 Notebook] FP-Growth / Apriori → Association Rules
Luật Kết Hợp + Diagnostics
```

---

## Điểm Nổi Bật Của Thiết Kế

| Tính năng | Chi tiết |
|---|---|
| **Leakage-safe** | Split theo thời gian, tag/feature chỉ dùng train data |
| **Reproducible** | Mỗi run có ID riêng, lưu toàn bộ config + metadata |
| **Modular** | Mỗi phase độc lập, dễ test và thay thế |
| **Memory-efficient** | Xóa DataFrame sau khi dùng xong từng phase |
| **Hard + Soft gates** | Phân biệt lỗi nghiêm trọng vs cảnh báo |
| **Configurable reduction** | 7 knob để kiểm soát trade-off speed vs coverage |
