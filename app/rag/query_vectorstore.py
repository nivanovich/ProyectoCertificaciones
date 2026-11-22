from app.rag.vectorstore import get_vectorstore
from app.llm.provider import get_llm_and_embeddings

def query_vectorstore():
    bundle = get_llm_and_embeddings()
    vectorstore = get_vectorstore(bundle.embeddings)
    
    # Realizar una consulta simple para verificar el contenido
    # Utiliza un método de ejemplo; necesitas ajustarlo a tus necesidades
    results = vectorstore.similarity_search_with_score('AWS Certified', k=10)
    
    for result in results:
        print(f"Content: {result[0].page_content}, Score: {result[1]}")

if __name__ == "__main__":
    query_vectorstore()
