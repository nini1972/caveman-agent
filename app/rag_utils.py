import os
import uuid
import chromadb
from google import genai
from google.genai import types
import google.auth

# Setup Google GenAI Client
_, project_id = google.auth.default()
if project_id:
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

client = genai.Client()

# Setup ChromaDB
# Store data in the project root instead of inside the app folder
CHROMA_DATA_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "chroma_data"))
chroma_client = chromadb.PersistentClient(path=CHROMA_DATA_PATH)

# gemini-embedding-001 outputs 3072-dim vectors (replaces retired text-embedding-004 at 768-dim)
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 3072
collection = chroma_client.get_or_create_collection(
    name="cave_wall",
    metadata={"hnsw:space": "cosine", "embedding_dim": EMBEDDING_DIM}
)

def get_embedding(text: str, task_type: str = 'RETRIEVAL_DOCUMENT') -> list[float]:
    """Generates an embedding for the given text using Gemini."""
    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config=types.EmbedContentConfig(task_type=task_type)
    )
    return response.embeddings[0].values

def _sanitize_metadata(metadata: dict | None) -> dict:
    """Coerces metadata values to ChromaDB-safe primitive types."""
    if not metadata:
        return {}
    clean: dict = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            clean[str(key)] = value
        else:
            clean[str(key)] = str(value)
    return clean


def add_to_vector_store(text: str, metadata: dict = None):
    """Adds a text entry and its embedding to the ChromaDB collection."""
    embedding = get_embedding(text, task_type='RETRIEVAL_DOCUMENT')
    collection.add(
        documents=[text],
        embeddings=[embedding],
        metadatas=[_sanitize_metadata(metadata)],
        ids=[f"lore_{uuid.uuid4().hex}"]
    )


def get_vector_store_count() -> int:
    """Returns the number of entries stored in the ChromaDB cave_wall collection."""
    return collection.count()


def search_vector_store(query: str, k: int = 5) -> list[dict]:
    """Searches the vector store for semantically similar entries."""
    count = collection.count()
    if count == 0:
        return []

    n_results = min(max(1, k), count)
    query_embedding = get_embedding(query, task_type='RETRIEVAL_QUERY')
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results
    )
    
    formatted_results = []
    if results['documents']:
        for i in range(len(results['documents'][0])):
            formatted_results.append({
                "document": results['documents'][0][i],
                "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                "distance": results['distances'][0][i] if results['distances'] else 0
            })
    return formatted_results
