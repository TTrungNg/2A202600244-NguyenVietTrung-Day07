from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from src import ArticleChunker, EmbeddingStore, KnowledgeBaseAgent
from src.models import Document

load_dotenv(override=False)

# --- LLM thật dùng OpenAI ---
_client = OpenAI()

def llm_fn(prompt: str) -> str:
    response = _client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=512,
    )
    return response.choices[0].message.content.strip()

# --- Load và chunk tài liệu ---
FILES = [
    ("01_luat_giao_thong_duong_bo.txt", "Luật Giao thông", "2008-11-13", "High"),
    ("luat_nvqs.txt",                   "Luật Hành chính", "2015-06-19", "High"),
    ("luathinhsu.txt",                  "Luật Hình sự",    "2015-11-27", "Critical"),
    ("luat_tieu_dung.txt",              "Luật Kinh tế",    "2020-08-26", "Medium"),
    ("luat_hon_nhan.txt",               "Luật Dân sự",     "2014-06-19", "Medium"),
    ("LuatLaoDong.txt",                 "Luật Lao động",   "2019-11-20", "High"),
]

chunker = ArticleChunker()
all_docs = []

for filename, category, date, urgency in FILES:
    path = Path("data") / filename
    if not path.exists():
        print(f"SKIP (not found): {filename}")
        continue
    text = path.read_text(encoding="utf-8")
    for chunk_text, article_num in chunker.chunk_with_metadata(text):
        all_docs.append(Document(
            id=f"{path.stem}_dieu_{article_num}",
            content=chunk_text,
            metadata={
                "source": filename,
                "category": category,
                "date": date,
                "urgency_level": urgency,
                "article_number": article_num,
            },
        ))

print(f"Loaded {len(all_docs)} chunks from {len(FILES)} files\n")

store = EmbeddingStore(collection_name="luat_vn")
store.add_documents(all_docs)

agent = KnowledgeBaseAgent(store=store, llm_fn=llm_fn)

# --- Benchmark ---
QUERIES = [
    "Nếu một cá nhân có hành vi trốn tránh nghĩa vụ quân sự, đồng thời thực hiện hành vi kinh doanh hàng hóa không rõ nguồn gốc hoặc thay đổi nhãn mác (đè tem) thì sẽ bị xem xét xử lý như thế nào theo quy định của pháp luật hiện hành?",
    "Thời hạn đi tù là bao lâu?",
    "Công thức nấu món phở bò Nam Định truyền thống là gì?",
    "Điều 101 Luật Giao thông đường bộ quy định về nội dung gì?",
    "Mức phạt nồng độ cồn?",
]

for i, query in enumerate(QUERIES, 1):
    print(f"{'='*60}")
    print(f"Query {i}: {query[:80]}...")
    results = store.search(query, top_k=3)
    for j, r in enumerate(results, 1):
        print(f"  Top-{j} | score={r['score']:.4f} | {r['metadata']['source']} Điều {r['metadata']['article_number']}")
        print(f"         | {r['content'][:120].replace(chr(10), ' ')}...")
    answer = agent.answer(query, top_k=3)
    print(f"\n  Agent: {answer}\n")
