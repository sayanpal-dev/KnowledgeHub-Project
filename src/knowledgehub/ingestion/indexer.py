#Convert document chunks into vector embeddings and store them in 
#ChromaDB for semantic retrieval 

import os
from pathlib import Path
import time
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

ROOT = Path(__file__).resolve().parents[3]

load_dotenv(ROOT / ".env")

def get_embeddings():
    return GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-001",
        google_api_key=os.environ["GOOGLE_API_KEY"]
    )

def get_vectorstore():
    return Chroma(
        collection_name="knowledgehub_v2",
        embedding_function=get_embeddings(),
        persist_directory=str(ROOT / "chroma_db")
    )

def index_documents(chunks):
    #Stores embeddings in ChromaDB
    vectorstore = get_vectorstore()

    if not chunks:
        raise ValueError("No chunks provided for indexing")

    batch_size = 20

    for i in range(0, len(chunks), batch_size):

        batch = chunks[i:i + batch_size]

        ids = [
            f"{chunk.metadata['document_id']}_{i + j}"
            for j, chunk in enumerate(batch)
        ]

        vectorstore.add_documents(
            documents=batch,
            ids=ids
        )

        print(f"Indexed {min(i + batch_size, len(chunks))}/{len(chunks)}")

        if i + batch_size < len(chunks):
            time.sleep(60)

    return vectorstore