# onco-variant-guard/src/rag/rag_answer.py
"""
RAG-based question answering with retrieval + cited explanations.
Uses local retrieval + templated response generation (no external API).
"""
import argparse
import json
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from src.rag.safety import apply_safety_checks
from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class RAGSystem:
    """RAG system for evidence-grounded explanations."""
    
    def __init__(self, index_dir: Path):
        """
        Initialize RAG system.
        
        Args:
            index_dir: Directory containing FAISS index and metadata
        """
        self.index_dir = index_dir
        
        # Load config
        config_path = index_dir / "config.json"
        with open(config_path, 'r') as f:
            self.config = json.load(f)
        
        # Load metadata
        metadata_path = index_dir / "metadata.json"
        with open(metadata_path, 'r') as f:
            data = json.load(f)
            self.chunks = data['chunks']
            self.metadata = data['metadata']
        
        # Load FAISS index
        index_path = index_dir / "faiss.index"
        self.index = faiss.read_index(str(index_path))
        
        # Load embedding model with GPU support
        import torch
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = SentenceTransformer(self.config['model_name'], device=device)
        
        logger.info(f"Loaded RAG system with {len(self.chunks)} chunks")
        logger.info(f"Using device: {device}")
    
    def retrieve(self, query: str, top_k: int = 5, gene_filter: str = None, variation_filter: str = None) -> List[Dict]:
        """
        Retrieve relevant chunks.
        
        Args:
            query: Search query
            top_k: Number of results to return
            gene_filter: Optional gene name filter
            variation_filter: Optional variation filter
            
        Returns:
            List of retrieved chunks with metadata
        """
        # Encode query
        query_embedding = self.model.encode([query], convert_to_numpy=True)
        faiss.normalize_L2(query_embedding)
        
        # Search - retrieve more candidates if filtering
        search_k = top_k * 10 if (gene_filter or variation_filter) else top_k
        distances, indices = self.index.search(query_embedding, search_k)
        
        # Collect results
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx == -1:  # FAISS returns -1 for empty slots
                continue
            
            chunk_meta = self.metadata[idx]
            
            # Apply filters
            if gene_filter and chunk_meta['gene'] != gene_filter:
                continue
            if variation_filter and chunk_meta['variation'] != variation_filter:
                continue
            
            results.append({
                'chunk': self.chunks[idx],
                'similarity': float(dist),
                'id': chunk_meta['id'],
                'gene': chunk_meta['gene'],
                'variation': chunk_meta['variation'],
                'label': chunk_meta['label'],
                'chunk_idx': chunk_meta['chunk_idx']
            })
            
            if len(results) >= top_k:
                break
        
        return results
    
    def generate_explanation(self, query: str, retrieved_chunks: List[Dict]) -> str:
        """
        Generate cited explanation from retrieved chunks.
        Uses extractive summarization (no external API).
        
        Args:
            query: User query
            retrieved_chunks: Retrieved chunks with metadata
            
        Returns:
            Generated explanation with citations
        """
        if not retrieved_chunks:
            return "No relevant evidence found in the database."
        
        # Build explanation
        explanation_parts = []
        
        # Introduction
        top_chunk = retrieved_chunks[0]
        explanation_parts.append(
            f"Based on the evidence for {top_chunk['gene']} {top_chunk['variation']}, "
            f"the following information is relevant:\n"
        )
        
        # Add cited snippets
        for rank, chunk_info in enumerate(retrieved_chunks[:3], 1):
            snippet = chunk_info['chunk'][:300] + "..." if len(chunk_info['chunk']) > 300 else chunk_info['chunk']
            citation = f"[ID:{chunk_info['id']}, rank:{rank}, similarity:{chunk_info['similarity']:.3f}]"
            
            explanation_parts.append(f"\n{rank}. {snippet}")
            explanation_parts.append(f"   {citation}\n")
        
        # Summary
        unique_ids = set(c['id'] for c in retrieved_chunks)
        explanation_parts.append(
            f"\nThis information is synthesized from {len(unique_ids)} evidence document(s) "
            f"with an average retrieval similarity of {np.mean([c['similarity'] for c in retrieved_chunks]):.3f}."
        )
        
        return "".join(explanation_parts)
    
    def answer(
        self,
        query: str,
        gene: str = None,
        variation: str = None,
        top_k: int = 5,
        confidence_threshold: float = 0.6,
        similarity_threshold: float = 0.3
    ) -> Dict:
        """
        Answer query with safety checks.
        
        Args:
            query: User query
            gene: Optional gene filter
            variation: Optional variation filter
            top_k: Number of chunks to retrieve
            confidence_threshold: Abstention confidence threshold
            similarity_threshold: Abstention similarity threshold
            
        Returns:
            Response dictionary with explanation and metadata
        """
        # Apply safety checks
        is_safe, processed_query, warning = apply_safety_checks(query)
        
        if not is_safe:
            return {
                'status': 'blocked',
                'explanation': warning,
                'query': query,
                'processed_query': processed_query
            }
        
        # Retrieve
        retrieved = self.retrieve(processed_query, top_k, gene, variation)
        
        if not retrieved:
            return {
                'status': 'no_results',
                'explanation': "No relevant evidence found for the specified gene/variation combination.",
                'query': query,
                'processed_query': processed_query,
                'warning': warning
            }
        
        # Check abstention policy
        max_similarity = retrieved[0]['similarity']
        should_abstain_flag, abstain_reason = False, ""
        
        if max_similarity < similarity_threshold:
            should_abstain_flag = True
            abstain_reason = f"Low retrieval similarity ({max_similarity:.3f} < {similarity_threshold})"
        
        if should_abstain_flag:
            explanation = f"INSUFFICIENT EVIDENCE: {abstain_reason}\n\n"
            explanation += "Retrieved snippets (for reference only):\n"
            for rank, chunk_info in enumerate(retrieved[:3], 1):
                snippet = chunk_info['chunk'][:200] + "..."
                explanation += f"\n{rank}. {snippet} [ID:{chunk_info['id']}, similarity:{chunk_info['similarity']:.3f}]\n"
            
            return {
                'status': 'abstained',
                'explanation': explanation,
                'query': query,
                'processed_query': processed_query,
                'warning': warning,
                'retrieved_chunks': retrieved
            }
        
        # Generate explanation
        explanation = self.generate_explanation(processed_query, retrieved)
        
        return {
            'status': 'success',
            'explanation': explanation,
            'query': query,
            'processed_query': processed_query,
            'warning': warning,
            'retrieved_chunks': retrieved,
            'num_retrieved': len(retrieved),
            'max_similarity': max_similarity
        }


def main():
    parser = argparse.ArgumentParser(
        description="Query RAG system for evidence-grounded explanations"
    )
    parser.add_argument(
        "--index",
        type=Path,
        required=True,
        help="Path to RAG index directory"
    )
    parser.add_argument(
        "--query",
        type=str,
        required=True,
        help="Query string"
    )
    parser.add_argument(
        "--gene",
        type=str,
        help="Optional gene filter"
    )
    parser.add_argument(
        "--variation",
        type=str,
        help="Optional variation filter"
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of chunks to retrieve (default: 5)"
    )
    
    args = parser.parse_args()
    
    # Initialize RAG system
    logger.info(f"Loading RAG system from {args.index}")
    rag = RAGSystem(args.index)
    
    # Query
    logger.info(f"Query: {args.query}")
    if args.gene:
        logger.info(f"Gene filter: {args.gene}")
    if args.variation:
        logger.info(f"Variation filter: {args.variation}")
    
    response = rag.answer(
        args.query,
        gene=args.gene,
        variation=args.variation,
        top_k=args.top_k
    )
    
    # Display results
    print("\n" + "="*80)
    print(f"STATUS: {response['status'].upper()}")
    print("="*80)
    
    if response.get('warning'):
        print(f"\n⚠️  WARNING: {response['warning']}\n")
    
    print(f"\nOriginal query: {response['query']}")
    if response['processed_query'] != response['query']:
        print(f"Processed query: {response['processed_query']}")
    
    print(f"\n{response['explanation']}")
    
    if response['status'] == 'success':
        print(f"\nRetrieved {response['num_retrieved']} chunks")
        print(f"Max similarity: {response['max_similarity']:.3f}")
    
    print("\n" + "="*80)
    
    # Disclaimer
    print("\n⚠️  DISCLAIMER: This is a research prototype. Not for clinical use.")
    print("Always consult qualified healthcare professionals for medical advice.\n")


if __name__ == "__main__":
    main()
