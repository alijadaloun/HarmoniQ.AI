"""
RAG (Retrieval Augmented Generation) Chatbot for Music Knowledge
Simple RAG pipeline: chunking, embedding, vector database, retrieval, and LLM
"""

import os
import pickle
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import warnings
from dotenv import load_dotenv
warnings.filterwarnings("ignore")

# Load environment variables from project root
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)
# Also try loading from current directory (for app.py location)
load_dotenv()

try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

try:
    from transformers import pipeline
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class MusicRAGChatbot:
    """
    RAG Chatbot for music-related questions using PDF documents.
    Implements a simple RAG pipeline:
    1. Chunking: Split PDFs into text chunks
    2. Embedding: Generate embeddings using sentence transformers
    3. Vector Database: Store embeddings in FAISS
    4. Retrieval: Retrieve relevant chunks based on query
    5. LLM: Generate answers using Hugging Face Transformers (free, local)
    """
    
    def __init__(
        self,
        pdfs_dir: str = "music_recognition/pdfs",
        vector_db_path: str = "music_recognition/vector_db",
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        embedding_model: str = "all-MiniLM-L6-v2"
    ):
        """
        Initialize the RAG Chatbot.
        
        Args:
            pdfs_dir: Directory containing PDF files
            vector_db_path: Path to store/load vector database
            chunk_size: Size of text chunks in characters
            chunk_overlap: Overlap between chunks in characters
            embedding_model: Sentence transformer model name
        """
        self.pdfs_dir = Path(pdfs_dir)
        self.vector_db_path = Path(vector_db_path)
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedding_model_name = embedding_model
        
        # Initialize components
        self.embedding_model = None
        self.vector_index = None
        self.chunks = []
        self.chunk_metadata = []
        
        # Check dependencies
        if not PYPDF2_AVAILABLE:
            raise ImportError("PyPDF2 is required. Install with: pip install PyPDF2")
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            raise ImportError("sentence-transformers is required. Install with: pip install sentence-transformers")
        if not FAISS_AVAILABLE:
            raise ImportError("faiss-cpu is required. Install with: pip install faiss-cpu")
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError("transformers is required. Install with: pip install transformers torch")
        
        # Initialize Hugging Face model (free, local, no API key needed)
        # Using google/flan-t5-base - a free, lightweight model good at instruction following
        self.llm_model_name = "google/flan-t5-base"
        print(f"🔄 Loading free local LLM model: {self.llm_model_name}...")
        print("   (This may take a minute on first run - model will be downloaded)")
        try:
            # Use pipeline for easier handling
            device = 0 if torch.cuda.is_available() else -1
            self.text_generator = pipeline(
                "text2text-generation",
                model=self.llm_model_name,
                tokenizer=self.llm_model_name,
                device=device,
                model_kwargs={"torch_dtype": torch.float16 if torch.cuda.is_available() else torch.float32}
            )
            print("✅ Free LLM model loaded successfully!")
        except Exception as e:
            print(f"⚠️ Warning: Could not load {self.llm_model_name}: {e}")
            print("🔄 Trying alternative model: google/flan-t5-small...")
            try:
                self.llm_model_name = "google/flan-t5-small"
                device = 0 if torch.cuda.is_available() else -1
                self.text_generator = pipeline(
                    "text2text-generation",
                    model=self.llm_model_name,
                    tokenizer=self.llm_model_name,
                    device=device
                )
                print("✅ Alternative LLM model loaded successfully!")
            except Exception as e2:
                raise RuntimeError(f"Failed to load any LLM model. Please ensure transformers and torch are installed: {e2}")
        
        # Load or build vector database
        self._initialize_vector_db()
    
    def _initialize_vector_db(self):
        """Initialize or load the vector database."""
        # Check if vector DB exists
        index_path = self.vector_db_path / "index.faiss"
        chunks_path = self.vector_db_path / "chunks.pkl"
        metadata_path = self.vector_db_path / "metadata.pkl"
        
        if index_path.exists() and chunks_path.exists() and metadata_path.exists():
            # Load existing vector database
            try:
                self.vector_index = faiss.read_index(str(index_path))
                with open(chunks_path, 'rb') as f:
                    self.chunks = pickle.load(f)
                with open(metadata_path, 'rb') as f:
                    self.chunk_metadata = pickle.load(f)
                
                # Load embedding model
                self.embedding_model = SentenceTransformer(self.embedding_model_name)
                print(f"✅ Loaded existing vector database with {len(self.chunks)} chunks")
                return
            except Exception as e:
                print(f"⚠️ Error loading vector database: {e}. Rebuilding...")
        
        # Build new vector database
        self._build_vector_db()
    
    def _load_pdfs(self) -> List[Tuple[str, str]]:
        """
        Load all PDF files from the pdfs directory.
        
        Returns:
            List of tuples (filename, text_content)
        """
        pdf_texts = []
        
        if not self.pdfs_dir.exists():
            raise FileNotFoundError(f"PDFs directory not found: {self.pdfs_dir}")
        
        pdf_files = list(self.pdfs_dir.glob("*.pdf"))
        if not pdf_files:
            raise FileNotFoundError(f"No PDF files found in {self.pdfs_dir}")
        
        print(f"📚 Loading {len(pdf_files)} PDF files...")
        
        for pdf_file in pdf_files:
            try:
                text = self._extract_text_from_pdf(pdf_file)
                if text.strip():
                    pdf_texts.append((pdf_file.name, text))
                    print(f"  ✓ Loaded {pdf_file.name} ({len(text)} characters)")
            except Exception as e:
                print(f"  ✗ Error loading {pdf_file.name}: {e}")
        
        return pdf_texts
    
    def _extract_text_from_pdf(self, pdf_path: Path) -> str:
        """Extract text from a PDF file."""
        text = ""
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text
    
    def _chunk_text(self, text: str, source: str) -> List[Tuple[str, Dict]]:
        """
        Split text into chunks with overlap.
        
        Args:
            text: Text to chunk
            source: Source filename for metadata
            
        Returns:
            List of tuples (chunk_text, metadata_dict)
        """
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            chunk = text[start:end]
            
            # Skip empty chunks
            if chunk.strip():
                metadata = {
                    "source": source,
                    "start": start,
                    "end": min(end, len(text))
                }
                chunks.append((chunk, metadata))
            
            # Move start position with overlap
            start = end - self.chunk_overlap
        
        return chunks
    
    def _build_vector_db(self):
        """Build the vector database from PDFs."""
        print("🔨 Building vector database...")
        
        # Load PDFs
        pdf_texts = self._load_pdfs()
        
        if not pdf_texts:
            raise ValueError("No text extracted from PDFs")
        
        # Chunk all texts
        print("✂️ Chunking texts...")
        all_chunks = []
        for filename, text in pdf_texts:
            chunks = self._chunk_text(text, filename)
            all_chunks.extend(chunks)
        
        if not all_chunks:
            raise ValueError("No chunks created from PDFs")
        
        print(f"  Created {len(all_chunks)} chunks")
        
        # Generate embeddings
        print("🔢 Generating embeddings...")
        self.embedding_model = SentenceTransformer(self.embedding_model_name)
        chunk_texts = [chunk[0] for chunk in all_chunks]
        embeddings = self.embedding_model.encode(chunk_texts, show_progress_bar=True)
        
        # Create FAISS index
        print("💾 Creating FAISS index...")
        dimension = embeddings.shape[1]
        self.vector_index = faiss.IndexFlatL2(dimension)
        self.vector_index.add(embeddings.astype('float32'))
        
        # Store chunks and metadata
        self.chunks = [chunk[0] for chunk in all_chunks]
        self.chunk_metadata = [chunk[1] for chunk in all_chunks]
        
        # Save vector database
        self.vector_db_path.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.vector_index, str(self.vector_db_path / "index.faiss"))
        with open(self.vector_db_path / "chunks.pkl", 'wb') as f:
            pickle.dump(self.chunks, f)
        with open(self.vector_db_path / "metadata.pkl", 'wb') as f:
            pickle.dump(self.chunk_metadata, f)
        
        print(f"✅ Vector database built and saved with {len(self.chunks)} chunks")
    
    def _retrieve_relevant_chunks(self, query: str, top_k: int = 3) -> List[Tuple[str, Dict, float]]:
        """
        Retrieve relevant chunks for a query.
        
        Args:
            query: User query
            top_k: Number of chunks to retrieve
            
        Returns:
            List of tuples (chunk_text, metadata, similarity_score)
        """
        if self.vector_index is None or len(self.chunks) == 0:
            return []
        
        # Generate query embedding
        query_embedding = self.embedding_model.encode([query])
        
        # Search in FAISS
        k = min(top_k, len(self.chunks))
        distances, indices = self.vector_index.search(query_embedding.astype('float32'), k)
        
        # Retrieve chunks with metadata
        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(self.chunks):
                chunk_text = self.chunks[idx]
                metadata = self.chunk_metadata[idx]
                distance = float(distances[0][i])
                # Convert L2 distance to similarity (lower distance = higher similarity)
                similarity = 1.0 / (1.0 + distance)
                results.append((chunk_text, metadata, similarity))
        
        return results
    
    def _create_prompt(self, query: str, relevant_chunks: List[Tuple[str, Dict, float]]) -> str:
        """
        Create a prompt for the LLM with context from retrieved chunks.
        
        Args:
            query: User query
            relevant_chunks: Retrieved relevant chunks
            
        Returns:
            Formatted prompt string
        """
        context = "\n\n".join([
            f"[Source: {chunk[1]['source']}]\n{chunk[0]}"
            for chunk in relevant_chunks
        ])
        
        prompt = f"""You are a helpful music theory and practice assistant. Answer the user's question based on the provided context from music-related documents. If the context doesn't contain enough information to answer the question, say so.

Context from documents:
{context}

User Question: {query}

Answer:"""
        
        return prompt
    
    def query(self, question: str, top_k: int = 3) -> Dict[str, any]:
        """
        Query the RAG system with a question.
        
        Args:
            question: User question
            top_k: Number of relevant chunks to retrieve
            
        Returns:
            Dictionary with answer, sources, and retrieved chunks
        """
        if not question or not question.strip():
            return {
                "answer": "Please provide a question about music.",
                "sources": [],
                "chunks": []
            }
        
        # Retrieve relevant chunks
        relevant_chunks = self._retrieve_relevant_chunks(question, top_k=top_k)
        
        if not relevant_chunks:
            return {
                "answer": "I couldn't find relevant information in the documents to answer your question.",
                "sources": [],
                "chunks": []
            }
        
        # Create prompt with context
        prompt = self._create_prompt(question, relevant_chunks)
        
        # Generate answer using free local Hugging Face model
        try:
            # Truncate prompt if too long (T5 models have token limits)
            max_prompt_length = 400  # Leave room for generation
            if len(prompt) > max_prompt_length:
                # Keep the question and most relevant chunk
                prompt = f"""You are a helpful music theory and practice assistant. Answer the user's question based on the provided context.

Context from documents:
{relevant_chunks[0][0][:200]}...

User Question: {question}

Answer:"""
            
            # Generate answer using pipeline
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                result = self.text_generator(
                    prompt,
                    max_length=300,
                    min_length=50,
                    temperature=0.7,
                    do_sample=True,
                    num_return_sequences=1
                )
            
            # Extract answer from result
            answer = result[0]['generated_text'].strip()
            
            # Clean up the answer - remove prompt parts if included
            if "Answer:" in answer:
                answer = answer.split("Answer:")[-1].strip()
            if question.lower() in answer.lower():
                # Try to extract just the answer part
                parts = answer.split(question)
                if len(parts) > 1:
                    answer = parts[-1].strip()
            
            # If answer is too short, try a simpler approach
            if len(answer) < 20:
                # Create a simpler prompt
                simple_prompt = f"Question: {question}\nContext: {relevant_chunks[0][0][:150]}\nAnswer:"
                result = self.text_generator(
                    simple_prompt,
                    max_length=200,
                    min_length=30,
                    temperature=0.7
                )
                answer = result[0]['generated_text'].strip()
                if simple_prompt in answer:
                    answer = answer.replace(simple_prompt, "").strip()
            
            # Final fallback: if still no good answer, create a summary from chunks
            if not answer or len(answer) < 10:
                answer = f"Based on the retrieved documents: {relevant_chunks[0][0][:300]}..."
            
            # Extract unique sources
            sources = list(set([chunk[1]['source'] for chunk in relevant_chunks]))
            
            return {
                "answer": answer,
                "sources": sources,
                "chunks": [
                    {
                        "text": chunk[0][:200] + "..." if len(chunk[0]) > 200 else chunk[0],
                        "source": chunk[1]['source'],
                        "similarity": f"{chunk[2]:.3f}"
                    }
                    for chunk in relevant_chunks
                ]
            }
        except Exception as e:
            # Fallback: return a summary of the most relevant chunk
            try:
                if relevant_chunks:
                    best_chunk = relevant_chunks[0][0]
                    answer = f"Based on the retrieved information: {best_chunk[:400]}..."
                    if len(best_chunk) > 400:
                        answer += "..."
                else:
                    answer = f"Error generating answer: {str(e)}"
            except:
                answer = f"Error generating answer: {str(e)}"
            
            return {
                "answer": answer,
                "sources": list(set([chunk[1]['source'] for chunk in relevant_chunks])) if relevant_chunks else [],
                "chunks": [
                    {
                        "text": chunk[0][:200] + "..." if len(chunk[0]) > 200 else chunk[0],
                        "source": chunk[1]['source'],
                        "similarity": f"{chunk[2]:.3f}"
                    }
                    for chunk in relevant_chunks
                ] if relevant_chunks else []
            }
    
    def rebuild_vector_db(self):
        """Rebuild the vector database from scratch."""
        # Remove existing database
        index_path = self.vector_db_path / "index.faiss"
        chunks_path = self.vector_db_path / "chunks.pkl"
        metadata_path = self.vector_db_path / "metadata.pkl"
        
        for path in [index_path, chunks_path, metadata_path]:
            if path.exists():
                path.unlink()
        
        # Rebuild
        self._build_vector_db()


def create_rag_chatbot(
    pdfs_dir: str = "music_recognition/pdfs",
    vector_db_path: str = "music_recognition/vector_db",
    chunk_size: int = 500,
    chunk_overlap: int = 50
) -> MusicRAGChatbot:
    """
    Factory function to create a MusicRAGChatbot instance.
    
    Args:
        pdfs_dir: Directory containing PDF files
        vector_db_path: Path to store/load vector database
        chunk_size: Size of text chunks
        chunk_overlap: Overlap between chunks
        
    Returns:
        MusicRAGChatbot instance
    """
    return MusicRAGChatbot(
        pdfs_dir=pdfs_dir,
        vector_db_path=vector_db_path,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

