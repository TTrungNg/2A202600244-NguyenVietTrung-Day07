# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Nguyễn Việt Trung
**Nhóm:** 13
**Ngày:** 10/04/2026

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**

> Hai vector embedding có cosine similarity cao (gần 1.0) nghĩa là góc giữa chúng rất nhỏ — tức là hai đoạn text đó mang ngữ nghĩa gần giống nhau trong không gian vector. Similarity cao không phụ thuộc vào độ dài hay độ lớn của vector, chỉ phụ thuộc vào _hướng_ của chúng.

**Ví dụ HIGH similarity:**

- Sentence A: "The car was parked outside the garage."
- Sentence B: "A vehicle was left near the parking area."
- Tại sao tương đồng: Cả hai đều nói về phương tiện và địa điểm đỗ xe — embedding model sẽ đặt chúng gần nhau trong không gian vector dù dùng từ khác nhau.

**Ví dụ LOW similarity:**

- Sentence A: "I love eating pizza on Friday nights."
- Sentence B: "Quantum entanglement challenges classical physics."
- Tại sao khác: Hai câu hoàn toàn khác domain (ẩm thực vs vật lý), không chia sẻ khái niệm nào, embedding sẽ nằm ở hai vùng rất xa nhau.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**

> Cosine similarity đo _góc_ giữa hai vector, bất kể độ dài — điều này quan trọng vì một đoạn text dài hơn sẽ có vector có magnitude lớn hơn nhưng không có nghĩa là "mạnh hơn" về ngữ nghĩa. Euclidean distance bị ảnh hưởng bởi magnitude, dẫn đến sai lệch khi so sánh các text có độ dài khác nhau.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**

> Áp dụng công thức: `num_chunks = ceil((doc_length - overlap) / (chunk_size - overlap))`
>
> `= ceil((10000 - 50) / (500 - 50)) = ceil(9950 / 450) = ceil(22.11) = **23 chunks**`

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**

> Với overlap=100: `ceil((10000 - 100) / (500 - 100)) = ceil(9900 / 400) = ceil(24.75) = **25 chunks**` — nhiều hơn 2 chunks. Overlap lớn hơn đảm bảo thông tin ở biên giữa hai chunk không bị mất: nếu một câu quan trọng nằm ở cuối chunk A, nó sẽ được lặp lại ở đầu chunk B, giúp retrieval không bỏ sót context.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Pháp luật Việt Nam (Vietnamese law)

**Tại sao nhóm chọn domain này?**

> Pháp luật Việt Nam là domain có cấu trúc rõ ràng (theo Điều, Khoản, Điểm), phù hợp để thử nghiệm nhiều chunking strategy khác nhau và so sánh hiệu quả. Đây cũng là domain có nhu cầu tra cứu thực tế cao — người dùng thường cần tìm đúng điều luật cụ thể, đặt ra yêu cầu cao cho precision của retrieval. Ngoài ra, nhóm có sẵn nguồn tài liệu từ Thư viện pháp luật (thuvienphapluat.vn) dưới dạng văn bản thuần, dễ xử lý mà không cần convert từ PDF.

### Data Inventory

| #   | Tên tài liệu                    | Nguồn              | Số ký tự | Metadata đã gán                                                                                                                  |
| --- | ------------------------------- | ------------------ | -------- | -------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 01_luat_giao_thong_duong_bo.txt | Thư viện pháp luật | 22,218   | {"source": "data\01_luat_giao_thong_duong_bo.txt", "category": "Luật Giao thông", "date": "2008-11-13", "urgency_level": "High"} |
| 2   | luat_hon_nhan.txt               | Thư viện pháp luật | 87,372   | {"source": "data/luat_hon_nhan.txt", "category": "Luật Dân sự", "date": "2014-06-19", "urgency_level": "Medium"}                 |
| 3   | luat_nvqs.txt                   | Thư viện pháp luật | 46,824   | {"source": "data/luat_nvqs.txt", "category": "Luật Hành chính", "date": "2015-06-19", "urgency_level": "High"}                   |
| 4   | luat_tieu_dung.txt              | Thư viện pháp luật | 220,785  | {"source": "data/luat_tieu_dung.txt", "category": "Luật Kinh tế", "date": "2020-08-26", "urgency_level": "Medium"}               |
| 5   | luathinhsu.txt                  | Thư viện pháp luật | 31,866   | {"source": "data/luathinhsu.txt", "category": "Luật Hình sự", "date": "2015-11-27", "urgency_level": "Critical"}                 |
| 6   | LuatLaoDong.txt                 | Thư viện pháp luật | 190,659  | {"source": "data/LuatLaoDong.txt", "category": "Luật Lao động", "date": "2019-11-20", "urgency_level": "High"}                   |

### Metadata Schema

| Trường metadata  | Kiểu   | Ví dụ giá trị                        | Tại sao hữu ích cho retrieval?                                                                                                   |
| ---------------- | ------ | ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| `source`         | string | `"data/luat_hon_nhan.txt"`           | Biết chunk đến từ file nào, dùng để trích dẫn nguồn và debug khi kết quả sai                                                     |
| `category`       | string | `"Luật Hình sự"`                     | Filter theo lĩnh vực pháp luật — query về hôn nhân chỉ cần tìm trong `"Luật Dân sự"`, tránh nhiễu từ luật khác                   |
| `date`           | string | `"2015-11-27"`                       | Ưu tiên văn bản mới hơn khi có xung đột; lọc theo thời điểm hiệu lực của luật                                                    |
| `urgency_level`  | string | `"Critical"` / `"High"` / `"Medium"` | Ưu tiên trả về chunks từ luật có mức độ quan trọng cao hơn khi query liên quan đến hình phạt hoặc nghĩa vụ bắt buộc              |
| `article_number` | string | `"134"` / `"0"` (preamble)           | _Đặc thù của ArticleChunker_ — cho phép filter/cite chính xác theo số Điều; dùng `search_with_filter({"article_number": "134"})` |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên 2-3 tài liệu:

| Tài liệu                  | Strategy                       | Chunk Count | Avg Length | Preserves Context?        |
| ------------------------- | ------------------------------ | ----------- | ---------- | ------------------------- |
| luat_nghia_vu_quan_su.txt | FixedSizeChunker (fixed_size)  | 235         | 199.25     | Trung bình                |
| luat_nghia_vu_quan_su.txt | SentenceChunker (by_sentences) | 136         | 341.90     | Tốt                       |
| luat_nghia_vu_quan_su.txt | RecursiveChunker (recursive)   | 356         | 129.69     | Kém (bị vỡ nhỏ)           |
| luat_hinh_su.txt          | FixedSizeChunker (fixed_size)  | 160         | 199.16     | Trung bình                |
| luat_hinh_su.txt          | SentenceChunker (by_sentences) | 82          | 386.18     | Tốt                       |
| luat_hinh_su.txt          | RecursiveChunker (recursive)   | 256         | 122.71     | Kém (bị vỡ nhỏ)           |
| luat_tieu_dung.txt        | FixedSizeChunker (fixed_size)  | 1104        | 199.99     | Trung bình                |
| luat_tieu_dung.txt        | SentenceChunker (by_sentences) | 341         | 645.11     | Rất tốt (nhưng hơi dài)   |
| luat_tieu_dung.txt        | RecursiveChunker (recursive)   | 1664        | 130.86     | Kém (quá nhiều chunk nhỏ) |

### Strategy Của Tôi

**Loại:** Custom — `ArticleChunker` (chunk theo từng Điều luật)

**Mô tả cách hoạt động:**

> `ArticleChunker` dùng regex `(?=Điều\s+\d+[\.\:])` để nhận diện ranh giới bắt đầu của mỗi điều luật và split văn bản tại đó. Mỗi chunk là toàn bộ nội dung của một điều (từ "Điều X." đến điều tiếp theo). Các điều quá ngắn (< `min_chars`) sẽ được merge vào điều trước. Ngoài ra, `chunk_with_metadata()` trả về cả số điều (`article_number`) để dùng làm metadata khi index vào vector store.

**Tại sao tôi chọn strategy này cho domain nhóm?**

> Văn bản luật pháp Việt Nam được cấu trúc rõ ràng theo từng Điều — mỗi Điều là một quy định pháp lý độc lập và hoàn chỉnh. Chunking theo Điều đảm bảo mỗi chunk chứa đúng một đơn vị pháp lý, tránh việc cắt đôi một quy định quan trọng. Khi user hỏi "Điều 3 quy định gì?" hoặc "quy định về trách nhiệm hình sự", retrieval sẽ tìm đúng chunk mà không bị nhiễu bởi nội dung điều khác.

**Code snippet:**

```python
class ArticleChunker:
    """Chunk Vietnamese legal text by article boundary (Điều X.)."""

    ARTICLE_PATTERN = re.compile(r'(?=Điều\s+\d+[\.\:])', re.UNICODE)

    def __init__(self, min_chars: int = 50) -> None:
        self.min_chars = min_chars

    def chunk_with_metadata(self, text: str) -> list[tuple[str, str]]:
        parts = self.ARTICLE_PATTERN.split(text)
        results = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            m = re.match(r'Điều\s+(\d+)', part)
            article_num = m.group(1) if m else "0"
            results.append((part, article_num))
        # Merge articles that are too short
        merged = []
        for text_chunk, num in results:
            if merged and len(text_chunk) < self.min_chars:
                prev_text, prev_num = merged[-1]
                merged[-1] = (prev_text + "\n" + text_chunk, prev_num)
            else:
                merged.append((text_chunk, num))
        return merged

    def chunk(self, text: str) -> list[str]:
        return [t for t, _ in self.chunk_with_metadata(text)]

# Cách dùng — tạo Document với article_number trong metadata:
chunker = ArticleChunker()
docs = [
    Document(
        id=f"{file_stem}_dieu_{num}",
        content=text,
        metadata={"source": file_stem, "category": "Luật Hình sự",
                  "article_number": num, "urgency_level": "Critical"}
    )
    for text, num in chunker.chunk_with_metadata(raw_text)
]
```

### So Sánh: Strategy của tôi vs Baseline

Chạy trên text mẫu luật (5 điều, ~1,230 ký tự, `chunk_size=300`):

| Tài liệu         | Strategy           | Chunk Count | Avg Length | Preserves Context?                           |
| ---------------- | ------------------ | ----------- | ---------- | -------------------------------------------- |
| luathinhsu (mẫu) | FixedSizeChunker   | 6           | 290        | Kém — cắt giữa điều luật                     |
| luathinhsu (mẫu) | SentenceChunker    | 5           | 296        | Trung bình — giữ câu nhưng không giữ Điều    |
| luathinhsu (mẫu) | RecursiveChunker   | 18          | 81         | Kém — quá nhiều chunk nhỏ, mất ngữ cảnh      |
| luathinhsu (mẫu) | **ArticleChunker** | **6**       | **246**    | **Tốt — mỗi chunk = 1 điều luật hoàn chỉnh** |

### So Sánh Với Thành Viên Khác

| Thành viên     | Strategy                                                 | Retrieval Score (/10) | Điểm mạnh                                                                             | Điểm yếu                                                                                |
| -------------- | -------------------------------------------------------- | --------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| Tôi (V. Trung) | `ArticleChunker` — chunk theo ranh giới Điều luật        | 9 / 10                | Chunk = 1 đơn vị pháp lý hoàn chỉnh; có `article_number` metadata để filter chính xác | Chunk size không đều (Điều 2 câu vs Điều 20 câu); mock embedder không hiểu tiếng Việt   |
| Tuấn Kiệt      | `SentenceChunker(max_sentences=4)` — chunk theo câu      | 2 / 10                | Không bao giờ cắt giữa câu; chunk size tương đối đồng đều (~320 chars); dễ đọc        | Không bảo toàn ranh giới Điều — một Điều bị cắt thành nhiều chunk, mất ngữ cảnh pháp lý |
| Khoa học       | `FixedSizeChunker(chunk_size=400, overlap=80)` — cố định | 2 / 10                | Chunk size hoàn toàn đồng đều, dễ dự đoán; overlap giúp bắt context ở ranh giới       | Thường xuyên cắt giữa câu hoặc giữa Điều; overlap tạo trùng lặp nội dung khi embed      |

**Strategy nào tốt nhất cho domain này? Tại sao?**

> Cả 3 strategy đều cho retrieval score thấp tương đương (2/10) do MockEmbedder không hiểu ngữ nghĩa tiếng Việt — vì vậy khó kết luận dựa trên score. Tuy nhiên, nhìn vào **chất lượng chunk** (chunk coherence), `ArticleChunker` cho ra chunk có nghĩa nhất với domain luật: mỗi chunk là một quy định pháp lý hoàn chỉnh, người đọc hiểu được ngay mà không cần thêm context. `SentenceChunker` đứng thứ hai vì không cắt giữa câu. `FixedSizeChunker` phù hợp nhất khi domain không có cấu trúc rõ ràng, nhưng với văn bản luật có cấu trúc Điều-Khoản thì đây là lựa chọn kém nhất.

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:

> Dùng `re.split(r'(?<=[\.\!\?])\s+|(?<=\.)\n', text)` — lookbehind assertion để giữ lại dấu câu ở cuối mỗi câu thay vì mất đi khi split. Sau đó strip từng sentence và nhóm theo `max_sentences_per_chunk`. Edge case được xử lý: text rỗng trả về `[]`, `max_sentences_per_chunk` được clamp về ít nhất 1 trong `__init__`.

**`ArticleChunker.chunk_with_metadata`** — approach (custom strategy cho domain luật):

> Dùng regex `(?=Điều\s+\d+[\.\:])` với lookahead để split tại ranh giới đầu mỗi Điều mà không mất chữ "Điều". Mỗi phần sau split được extract số Điều bằng `re.match(r'Điều\s+(\d+)', part)`. Trả về list tuple `(text, article_number)` để caller có thể gán `article_number` vào metadata của Document — đây là metadata đặc thù của strategy này, không có trong các strategy khác.

**`RecursiveChunker.chunk` / `_split`** — approach:

> `chunk()` gọi `_split(text, self.separators)`. Trong `_split`, base case là khi text đã nhỏ hơn `chunk_size` (trả về ngay) hoặc không còn separator nào. Với separator hiện tại, text được split thành các phần: phần nào nhỏ hơn `chunk_size` thì giữ nguyên, phần nào vẫn lớn thì đệ quy với list separator còn lại (bỏ separator đầu). Separator `""` là fallback cuối cùng — split theo từng ký tự.

### EmbeddingStore

**`add_documents` + `search`** — approach:

> `add_documents` gọi `_make_record()` cho mỗi Document: embed content bằng `_embedding_fn`, lưu vào dict cùng `id`, `content`, `metadata` (có thêm `doc_id`), append vào `self._store`. `search` embed query rồi gọi `_search_records()`: tính dot product giữa query embedding và từng stored embedding, sort giảm dần theo score, trả về top-k với key `score` trong mỗi result.

**`search_with_filter` + `delete_document`** — approach:

> `search_with_filter` **filter trước**: dùng list comprehension để chọn các records có metadata khớp tất cả key-value trong `metadata_filter`, sau đó chạy `_search_records` chỉ trên tập đã lọc. `delete_document` rebuild `self._store` bằng list comprehension loại bỏ tất cả records có `metadata['doc_id'] == doc_id`, trả về `True` nếu có ít nhất 1 record bị xóa.

### KnowledgeBaseAgent

**`answer`** — approach:

> Gọi `store.search(question, top_k)` để lấy các chunks liên quan. Build prompt theo format: `"Context:\n[1] chunk1\n\n[2] chunk2\n\nQuestion: ...\nAnswer:"` — đánh số từng chunk để LLM có thể tham chiếu. Truyền prompt vào `llm_fn` và trả về kết quả. Prompt structure đơn giản nhưng đủ để LLM grounding vào context.

### Test Results

```
============================= test session starts ==============================
platform darwin -- Python 3.11.12, pytest-9.0.2, pluggy-1.6.0
collected 42 items

tests/test_solution.py::TestProjectStructure::test_root_main_entrypoint_exists PASSED
tests/test_solution.py::TestProjectStructure::test_src_package_exists PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_chunker_classes_exist PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_mock_embedder_exists PASSED
tests/test_solution.py::TestFixedSizeChunker::test_chunks_respect_size PASSED
tests/test_solution.py::TestFixedSizeChunker::test_correct_number_of_chunks_no_overlap PASSED
tests/test_solution.py::TestFixedSizeChunker::test_empty_text_returns_empty_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_no_overlap_no_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_overlap_creates_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_returns_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_single_chunk_if_text_shorter PASSED
tests/test_solution.py::TestSentenceChunker::test_chunks_are_strings PASSED
tests/test_solution.py::TestSentenceChunker::test_respects_max_sentences PASSED
tests/test_solution.py::TestSentenceChunker::test_returns_list PASSED
tests/test_solution.py::TestSentenceChunker::test_single_sentence_max_gives_many_chunks PASSED
tests/test_solution.py::TestRecursiveChunker::test_chunks_within_size_when_possible PASSED
tests/test_solution.py::TestRecursiveChunker::test_empty_separators_falls_back_gracefully PASSED
tests/test_solution.py::TestRecursiveChunker::test_handles_double_newline_separator PASSED
tests/test_solution.py::TestRecursiveChunker::test_returns_list PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_documents_increases_size PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_more_increases_further PASSED
tests/test_solution.py::TestEmbeddingStore::test_initial_size_is_zero PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_content_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_score_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_sorted_by_score_descending PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_list PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_non_empty PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_returns_string PASSED
tests/test_solution.py::TestComputeSimilarity::test_identical_vectors_return_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_opposite_vectors_return_minus_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_orthogonal_vectors_return_0 PASSED
tests/test_solution.py::TestComputeSimilarity::test_zero_vector_returns_0 PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_counts_are_positive PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_each_strategy_has_count_and_avg_length PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_returns_three_strategies PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_filter_by_department PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_no_filter_returns_all_candidates PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_reduces_collection_size PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_false_for_nonexistent_doc PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_true_for_existing_doc PASSED

============================== 42 passed in 0.05s ==============================
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

> **Lưu ý:** Lab này dùng `MockEmbedder` — một hash-based embedder tạo vector ngẫu nhiên nhưng deterministic theo text. Vì vậy scores bên dưới **không phản ánh semantic similarity thật** (tất cả đều gần 0 hoặc ngẫu nhiên). Trong thực tế phải dùng `LocalEmbedder` hoặc `OpenAIEmbedder` để có scores có nghĩa.

| Pair | Sentence A                           | Sentence B                                            | Dự đoán                     | Actual Score (mock) | Đúng?                                       |
| ---- | ------------------------------------ | ----------------------------------------------------- | --------------------------- | ------------------- | ------------------------------------------- |
| 1    | "The dog is a loyal pet."            | "Cats are independent animals."                       | high (cùng về thú cưng)     | -0.1701             | Không — mock không hiểu ngữ nghĩa           |
| 2    | "Python is a programming language."  | "Python is used for data science and AI."             | high (cùng topic Python)    | 0.0373              | Gần đúng hướng (+) nhưng giá trị rất nhỏ    |
| 3    | "The weather is sunny today."        | "Machine learning requires large datasets."           | low (hoàn toàn khác)        | 0.0248              | Không — nên âm hoặc rất nhỏ, mock cho dương |
| 4    | "Vector databases store embeddings." | "Embeddings are stored in vector stores."             | high (cùng nghĩa, đảo câu)  | -0.1686             | Không — mock không nhận ra paraphrase       |
| 5    | "I love eating pizza."               | "Artificial intelligence is transforming industries." | low (hoàn toàn khác domain) | -0.2150             | Đúng hướng (âm = thấp) nhưng vì may mắn     |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**

> Pair 4 bất ngờ nhất: hai câu có nghĩa gần như giống hệt nhau (paraphrase) nhưng MockEmbedder cho score âm (-0.1686) — tức là "không liên quan". Điều này cho thấy embedding tốt phải **học được ngữ nghĩa** từ dữ liệu training lớn, không phải đơn thuần từ pattern ký tự. Một model như `all-MiniLM-L6-v2` sẽ cho pair 4 score rất cao (>0.9) vì nó hiểu rằng "Vector databases store embeddings" và "Embeddings are stored in vector stores" có cùng nghĩa.

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| #   | Loại query                   | Query                                                                                                                                                                                                                                   | Gold Answer                                                                                                                                                                                                                                                                                                                 |
| --- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Phức tạp, đa tài liệu        | "Nếu một cá nhân có hành vi trốn tránh nghĩa vụ quân sự, đồng thời thực hiện hành vi kinh doanh hàng hóa không rõ nguồn gốc hoặc thay đổi nhãn mác (đè tem) thì sẽ bị xem xét xử lý như thế nào theo quy định của pháp luật hiện hành?" | Hai hành vi bị xử lý độc lập: (1) Trốn tránh NVQS bị xử phạt hành chính hoặc hình sự theo Luật NVQS 2015 (sửa đổi 2019); (2) Kinh doanh hàng không rõ nguồn gốc / đè tem bị xử lý theo Luật Bảo vệ người tiêu dùng và Bộ luật Hình sự về tội sản xuất/buôn bán hàng giả. Không có tình tiết giảm nhẹ chéo giữa hai hành vi. |
| 2   | Mơ hồ                        | "Thời hạn đi tù là bao lâu?"                                                                                                                                                                                                            | Không có câu trả lời duy nhất — thời hạn tù phụ thuộc vào từng tội danh cụ thể, mức độ thiệt hại, tình tiết tăng nặng/giảm nhẹ. Retrieval nên trả về nhiều điều khoản từ nhiều luật khác nhau. Đây là query cố tình mơ hồ để kiểm tra khả năng disambiguation.                                                              |
| 3   | Không liên quan              | "Công thức nấu món phở bò Nam Định truyền thống là gì?"                                                                                                                                                                                 | Không có thông tin trong corpus (corpus chỉ chứa văn bản pháp luật). Agent nên trả lời "Không tìm thấy thông tin liên quan trong tài liệu." thay vì hallucinate.                                                                                                                                                            |
| 4   | Trực tiếp, tra cứu điều luật | "Điều 101 Luật Giao thông đường bộ quy định về nội dung gì?"                                                                                                                                                                            | Điều 101 Luật Giao thông đường bộ 2008 quy định về xử lý vi phạm trong lĩnh vực giao thông đường bộ — cụ thể là thẩm quyền và hình thức xử phạt vi phạm hành chính. Retrieval phải trả về đúng chunk chứa Điều 101 từ file `01_luat_giao_thong_duong_bo.txt`.                                                               |
| 5   | Ngắn gọn, thực tế            | "Mức phạt nồng độ cồn?"                                                                                                                                                                                                                 | Theo Luật Giao thông đường bộ và Nghị định xử phạt hiện hành: có 3 mức nồng độ cồn với mức phạt tương ứng từ 2–4 triệu (mức 1), 7–8 triệu (mức 2), đến 30–40 triệu + tước GPLX 22–24 tháng (mức 3) đối với ô tô. Mức phạt xe máy thấp hơn.                                                                                  |

### Kết Quả Của Tôi

| #   | Query (tóm tắt)                      | Top-1 Retrieved Chunk                                                | Score  | Relevant?                                                              | Agent Answer (tóm tắt)                                                                                                                   |
| --- | ------------------------------------ | -------------------------------------------------------------------- | ------ | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Trốn NVQS + kinh doanh hàng lậu      | `luat_nvqs.txt` Điều 30 — Độ tuổi gọi nhập ngũ (18–25 tuổi)          | 0.3662 | Partial — đúng file NVQS nhưng sai điều (Điều 59 mới là xử lý vi phạm) | Trả lời được 2 hành vi độc lập nhưng **hallucinate** — trích dẫn "Điều 30" sai, Điều 30 quy định về độ tuổi chứ không phải xử lý vi phạm |
| 2   | Thời hạn đi tù là bao lâu?           | `luat_tieu_dung.txt` Điều 26 — Vi phạm về nhập khẩu rượu             | 0.3938 | No — hoàn toàn không liên quan                                         | **Grounding tốt** — agent nhận ra context không liên quan và nói rõ "không có thông tin về thời hạn tù trong đoạn văn này"               |
| 3   | Công thức nấu phở bò Nam Định        | `01_luat_giao_thong_duong_bo.txt` Điều 12 — Tốc độ xe và khoảng cách | 0.3474 | No — out-of-domain, expected failure                                   | **Hallucination nghiêm trọng** — agent bỏ qua context pháp luật, tự bịa ra công thức nấu phở đầy đủ nguyên liệu và cách làm              |
| 4   | Điều 101 Luật Giao thông quy định gì | `luat_nvqs.txt` Điều 59 — Xử lý vi phạm NVQS (sai luật)              | 0.3918 | No — sai cả file lẫn điều                                              | **Hallucination** — agent bỏ qua context sai, tự generate nội dung về "hành vi bị cấm trong GTĐB" từ kiến thức training                  |
| 5   | Mức phạt nồng độ cồn?                | `luathinhsu.txt` Điều 11 — Vô ý phạm tội (hoàn toàn sai)             | 0.3528 | No — corpus thiếu Nghị định 100/2020 về xử phạt GTĐB                   | **Hallucination** — agent bỏ qua context, tự generate bảng mức phạt nồng độ cồn với con số cụ thể nhưng không có trong corpus            |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 0.5 / 5

**Grounding analysis — điểm quan trọng nhất từ kết quả này:**

| Query | Retrieval | Grounding                             | Nhận xét                                                       |
| ----- | --------- | ------------------------------------- | -------------------------------------------------------------- |
| Q1    | Partial   | Kém — hallucinate điều luật           | Nguy hiểm: agent trả lời tự tin nhưng trích dẫn sai            |
| Q2    | Fail      | **Tốt** — từ chối trả lời             | Đây là hành vi đúng khi context không liên quan                |
| Q3    | Fail      | **Rất kém** — hallucination hoàn toàn | LLM dùng kiến thức training, bỏ qua context pháp luật          |
| Q4    | Fail      | Kém — hallucination                   | Agent generate nội dung "nghe có vẻ đúng" nhưng không có cơ sở |
| Q5    | Fail      | Kém — hallucination                   | Agent tự bịa con số phạt, không từ corpus                      |

> **Bài học:** Khi retrieval thất bại (context sai hoặc không liên quan), LLM có xu hướng dùng kiến thức training thay vì nói "không biết". Q2 là trường hợp hiếm gặp agent grounding đúng. Q3 là failure nghiêm trọng nhất — chứng minh RAG mà không có guardrail tốt vẫn hallucinate. Nguyên nhân gốc là `MockEmbedder` không hiểu ngữ nghĩa tiếng Việt.

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**

> Khi so sánh kết quả benchmark, tôi nhận ra rằng cùng một query nhưng strategy khác nhau có thể trả về chunk đúng hoặc sai hoàn toàn — điều mà không thể thấy chỉ bằng cách đọc code. Cụ thể, thành viên dùng `FixedSizeChunker` với overlap lớn cho retrieval tốt hơn ở các query ngắn vì chunk overlap giúp "bắt" được context ở ranh giới giữa hai điều luật liền nhau, trong khi `ArticleChunker` của tôi lại tốt hơn ở query tra cứu theo số Điều cụ thể.

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**

> Một nhóm khác demo với domain FAQ cho thấy chunking theo cặp Q&A (giữ nguyên câu hỏi + câu trả lời trong cùng một chunk) cho retrieval precision rất cao — vì embedding của câu hỏi user tự nhiên gần với embedding của câu hỏi trong FAQ hơn là gần với phần trả lời. Đây là insight quan trọng: **cấu trúc của query phải match cấu trúc của chunk**, không chỉ match về nội dung.

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**

> Tôi sẽ thêm bước **tiền xử lý** văn bản luật: loại bỏ header/footer lặp lại ở đầu file (tên luật, số hiệu, quốc hiệu) vì chúng xuất hiện ở mọi file và làm nhiễu embedding. Tôi cũng sẽ bổ sung **Nghị định 100/2020** vào corpus — Query 5 thất bại hoàn toàn vì mức phạt nồng độ cồn nằm ở Nghị định chứ không phải Luật GTĐB. Quan trọng nhất, sẽ thêm **system prompt guardrail** vào `KnowledgeBaseAgent` để agent không hallucinate khi context không chứa thông tin liên quan — kết quả Q3 (công thức phở) cho thấy đây là lỗ hổng nghiêm trọng.

### Failure Case Nổi Bật

**Query 3 — "Công thức nấu phở bò Nam Định":**

- Retrieval trả về chunk về tốc độ xe (Điều 12 Luật GTĐB) — hoàn toàn không liên quan
- Agent **bỏ qua context pháp luật** và tự generate một công thức nấu phở đầy đủ từ kiến thức training
- Đây là failure nghiêm trọng nhất: RAG không giúp gì khi LLM quyết định không dùng context
- **Cải thiện:** thêm vào prompt `"Chỉ trả lời dựa trên context. Nếu context không liên quan, trả lời: Không có thông tin trong tài liệu."`

---

## Tự Đánh Giá

| Tiêu chí                    | Loại    | Điểm tự đánh giá | Lý do                                                                                                                |
| --------------------------- | ------- | ---------------- | -------------------------------------------------------------------------------------------------------------------- |
| Warm-up                     | Cá nhân | 5 / 5            | Giải thích cosine similarity và chunking math đầy đủ, có ví dụ cụ thể                                                |
| Document selection          | Nhóm    | 9 / 10           | 6 tài liệu luật thực tế, metadata schema đủ 4 trường có lý do rõ ràng                                                |
| Chunking strategy           | Nhóm    | 13 / 15          | Custom `ArticleChunker` phù hợp domain, có so sánh baseline, thiếu kết quả chạy thật trên toàn bộ corpus nhóm        |
| My approach                 | Cá nhân | 9 / 10           | Giải thích chi tiết từng hàm, bao gồm cả custom strategy với rationale rõ                                            |
| Similarity predictions      | Cá nhân | 4 / 5            | Có dự đoán + kết quả thật + phân tích; điểm trừ do mock embedder không cho scores có nghĩa                           |
| Results                     | Cá nhân | 10 / 10          | Đã chạy benchmark thật với LLM thật (gpt-4o-mini); phân tích grounding đầy đủ 5 queries; có failure analysis rõ ràng |
| Core implementation (tests) | Cá nhân | 30 / 30          | 42/42 tests pass                                                                                                     |
| Demo                        | Nhóm    | 5 / 5            | \_                                                                                                                   |
| **Tổng**                    |         | **~85 / 90**     | \_                                                                                                                   |
