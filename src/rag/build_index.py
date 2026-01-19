# onco-variant-guard/src/rag/build_index.py
"""
Build RAG retrieval index from evidence texts.
Uses sentence-transformers + FAISS for semantic search.
"""
import argparse
import json
from pathlib import Path
from typing import List, Dict

import pandas as pd
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


def chunk_text(text: str, max_length: int = 500, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping chunks.
    
    Args:
        text: Input text
        max_length: Max chunk length in characters
        overlap: Overlap between chunks
        
    Returns:
        List of text chunks
    """
    if len(text) <= max_length:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + max_length
        chunk = text[start:end]
        
        # Try to break at sentence boundary
        if end < len(text):
            last_period = chunk.rfind('.')
            if last_period > max_length // 2:
                end = start + last_period + 1
                chunk = text[start:end]
        
        chunks.append(chunk.strip())
        start = end - overlap
    
    return chunks


def build_index(data_path: Path, output_dir: Path, model_name: str = "all-MiniLM-L6-v2", chunk_size: int = 500):
    """
    Build RAG retrieval index.
    
    Args:
        data_path: Path to train.csv with evidence texts
        output_dir: Output directory for index
        model_name: Sentence transformer model name
        chunk_size: Max chunk size in characters
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load data
    logger.info(f"Loading data from {data_path}")
    df = pd.read_csv(data_path)
    logger.info(f"Loaded {len(df)} records")
    
    # Filter out rows with missing text
    df = df.dropna(subset=['text'])
    df['text'] = df['text'].astype(str)
    df = df[df['text'].str.strip() != '']
    logger.info(f"After filtering: {len(df)} records with valid text")
    
    # Prepare chunks
    logger.info("Chunking texts...")
    all_chunks = []
    chunk_metadata = []
    
    for idx, row in df.iterrows():
        text = row['text']
        chunks = chunk_text(text, max_length=chunk_size)
        
        for chunk_idx, chunk in enumerate(chunks):
            all_chunks.append(chunk)
            chunk_metadata.append({
                'id': int(row['id']),
                'gene': row['gene'],
                'variation': row['variation'],
                'label': int(row['label']),
                'chunk_idx': chunk_idx,
                'total_chunks': len(chunks)
            })
    
    logger.info(f"Created {len(all_chunks)} chunks from {len(df)} documents")
    
    # Load embedding model with GPU support
    logger.info(f"Loading embedding model: {model_name}")
    import torch
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"Using device: {device}")
    if device == 'cuda':
        logger.info(f"GPU: {torch.cuda.get_device_name(0)}")
        logger.info(f"GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    
    model = SentenceTransformer(model_name, device=device)
    
    # Generate embeddings (GPU accelerated if available)
    logger.info("Generating embeddings...")
    embeddings = model.encode(
        all_chunks,
        batch_size=32,
        show_progress_bar=True,
        convert_to_numpy=True,
        device=device
    )
    
    logger.info(f"Embeddings shape: {embeddings.shape}")
    
    # Build FAISS index
    logger.info("Building FAISS index...")
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)  # Inner product (for normalized embeddings)
    
    # Normalize embeddings for cosine similarity
    faiss.normalize_L2(embeddings)
    index.add(embeddings)
    
    logger.info(f"Index contains {index.ntotal} vectors")
    
    # Save index
    index_path = output_dir / "faiss.index"
    faiss.write_index(index, str(index_path))
    logger.info(f"Saved FAISS index to: {index_path}")
    
    # Save metadata
    metadata_path = output_dir / "metadata.json"
    with open(metadata_path, 'w') as f:
        json.dump({
            'chunks': all_chunks,
            'metadata': chunk_metadata,
            'model_name': model_name,
            'dimension': dimension,
            'num_chunks': len(all_chunks),
            'num_documents': len(df)
        }, f)
    logger.info(f"Saved metadata to: {metadata_path}")
    
    # Save config
    config_path = output_dir / "config.json"
    with open(config_path, 'w') as f:
        json.dump({
            'model_name': model_name,
            'chunk_size': chunk_size,
            'dimension': dimension,
            'num_chunks': len(all_chunks),
            'num_documents': len(df)
        }, f, indent=2)
    logger.info(f"Saved config to: {config_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Build RAG retrieval index from evidence texts"
    )
    parser.add_argument(
        "--data",
        type=Path,
        required=True,
        help="Path to train.csv"
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output directory for index"
    )
    parser.add_argument(
        "--model",
        type=str,
        default="all-MiniLM-L6-v2",
        help="Sentence transformer model (default: all-MiniLM-L6-v2)"
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=500,
        help="Max chunk size in characters (default: 500)"
    )
    
    args = parser.parse_args()
    build_index(args.data, args.out, args.model, args.chunk_size)


if __name__ == "__main__":
    main()
