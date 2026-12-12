from .embedder import embed
from .crypto import sign, hash, validate_signature
import time

embedding_queue = []


def store_embeddings(filename):
    global embedding_queue
    if validate_embeddings(filename):
        return
    if filename in embedding_queue:
        return
    embedding_queue.append(filename)
    time.sleep(5)
    with open(filename, "rb") as f:
        file_content = f.read()

    try:
        embeddings = embed(filename, file_content)

        file_hash = hash(file_content)
        embed_hash = hash(embeddings)

        total_hash = file_hash + embed_hash
        sig = sign(total_hash)

        metadata = total_hash + sig

        with open(f"{filename}:vector", "wb") as f:
            f.write(embeddings)

        with open(f"{filename}:meta", "wb") as f:
            f.write(metadata)
    except:
        pass
    embedding_queue.remove(filename)


def validate_embeddings_err(filename):
    with open(f"{filename}:meta", "rb") as f:
        metadata = f.read()
    file_hash = metadata[:32]
    embed_hash = metadata[32:64]
    sig = metadata[64:]
    validate_signature(file_hash + embed_hash, sig)
    with open(filename, "rb") as f:
        assert hash(f.read()) == file_hash
    with open(f"{filename}:vector", "rb") as f:
        assert hash(f.read()) == embed_hash


def validate_embeddings(filename):
    try:
        validate_embeddings_err(filename)
        return True
    except:
        return False
