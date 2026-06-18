from app.services.embedding_service import get_embeddings
from app.services.pinecone_service import get_pinecone_index

def retrieve_relevant_projects(query: str, top_k: int = 2) -> str:
    embeddings = get_embeddings()
    index = get_pinecone_index()
    query_vector = embeddings.embed_query(query)
    results = index.query(vector=query_vector, top_k=top_k, include_metadata=True)
    
    context_parts = []
    if results.get('matches'):
        for match in results['matches']:
            context_parts.append(match['metadata']['text'])
            
    return "\n\n".join(context_parts)
