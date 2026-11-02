import chromadb

client = chromadb.Client()
collection = client.get_or_create_collection("docs")


def search(query: str):
    return collection.query(query_texts=[query], n_results=3)["documents"]
