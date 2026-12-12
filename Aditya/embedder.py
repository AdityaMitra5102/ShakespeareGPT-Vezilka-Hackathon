from amar.vezilka_embed import Embedder
import time
embedder = Embedder()
def embed(filename, file_content):
    # Amar will complete this
    print(f"Embedding {filename}")
    time.sleep(1)
    embeddings = embedder.embed_to_vector(filename, file_content)
    print("Embedding completed")
    return embeddings