from pinecone import Pinecone
from app.core.config import PINECONE_API_KEY

def get_pinecone_index(index_name: str = "brainvire-past-projects"):
    pc = Pinecone(api_key=PINECONE_API_KEY)
    return pc.Index(index_name)
