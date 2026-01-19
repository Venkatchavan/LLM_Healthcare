# onco-variant-guard/src/data_prep/build_dataset.py
"""
Build train/val dataset from raw Kaggle files.
Merges training_variants and training_text, performs stratified split.
"""
import argparse
import json
import re
from pathlib import Path
from typing import Tuple

import pandas as pd
from sklearn.model_selection import train_test_split

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


def parse_training_text(text_file: Path) -> pd.DataFrame:
    """
    Parse training_text file with format: ID||Text
    
    Args:
        text_file: Path to training_text file
        
    Returns:
        DataFrame with columns: id, text
    """
    logger.info(f"Parsing {text_file}")
    
    records = []
    with open(text_file, 'r', encoding='utf-8', errors='ignore') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            # Split on first occurrence of ||
            parts = line.split('||', 1)
            if len(parts) == 2:
                try:
                    record_id = int(parts[0])
                    text = parts[1].strip()
                    records.append({'id': record_id, 'text': text})
                except ValueError:
                    logger.warning(f"Line {line_num}: Invalid ID '{parts[0]}'")
            else:
                logger.warning(f"Line {line_num}: Missing || separator")
    
    df = pd.DataFrame(records)
    logger.info(f"Parsed {len(df)} records from training_text")
    return df


def clean_text(text: str) -> str:
    """
    Basic text cleaning: normalize whitespace.
    
    Args:
        text: Input text
        
    Returns:
        Cleaned text
    """
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def build_dataset(raw_dir: Path, output_dir: Path, val_size: float = 0.2, seed: int = 42):
    """
    Build train/val datasets from raw files.
    
    Args:
        raw_dir: Directory with raw Kaggle files
        output_dir: Directory to save processed datasets
        val_size: Validation split fraction
        seed: Random seed for reproducibility
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load variants
    variants_file = raw_dir / "training_variants"
    if not variants_file.exists():
        logger.error(f"File not found: {variants_file}")
        raise FileNotFoundError(f"Missing {variants_file}")
    
    logger.info(f"Loading {variants_file}")
    variants_df = pd.read_csv(variants_file)
    logger.info(f"Loaded {len(variants_df)} variants")
    logger.info(f"Columns: {variants_df.columns.tolist()}")
    
    # Load text
    text_file = raw_dir / "training_text"
    if not text_file.exists():
        logger.error(f"File not found: {text_file}")
        raise FileNotFoundError(f"Missing {text_file}")
    
    text_df = parse_training_text(text_file)
    
    # Merge
    logger.info("Merging variants and text")
    df = variants_df.merge(text_df, left_on='ID', right_on='id', how='inner')
    logger.info(f"Merged dataset size: {len(df)}")
    
    # Rename columns
    df = df.rename(columns={
        'ID': 'id',
        'Gene': 'gene',
        'Variation': 'variation',
        'Class': 'label_original'
    })
    
    # Remove any rows with missing text BEFORE cleaning
    before = len(df)
    df = df.dropna(subset=['text'])
    after = len(df)
    if before != after:
        logger.warning(f"Dropped {before - after} rows with missing text")
    
    # Clean text
    logger.info("Cleaning text")
    df['text'] = df['text'].apply(clean_text)
    
    # Remove empty strings after cleaning
    before = len(df)
    df = df[df['text'].str.strip() != '']
    after = len(df)
    if before != after:
        logger.warning(f"Dropped {before - after} rows with empty text after cleaning")
    
    # Convert labels from 1-9 to 0-8
    df['label'] = df['label_original'] - 1
    
    # Select final columns
    df = df[['id', 'gene', 'variation', 'text', 'label', 'label_original']]
    
    # Stratified split
    logger.info(f"Performing stratified split (val_size={val_size}, seed={seed})")
    train_df, val_df = train_test_split(
        df,
        test_size=val_size,
        stratify=df['label'],
        random_state=seed
    )
    
    logger.info(f"Train size: {len(train_df)}, Val size: {len(val_df)}")
    
    # Save datasets
    train_path = output_dir / "train.csv"
    val_path = output_dir / "val.csv"
    
    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    
    logger.info(f"Saved train to: {train_path}")
    logger.info(f"Saved val to: {val_path}")
    
    # Generate dataset report
    report = {
        "total_samples": len(df),
        "train_samples": len(train_df),
        "val_samples": len(val_df),
        "num_classes": df['label'].nunique(),
        "label_distribution": df['label'].value_counts().sort_index().to_dict(),
        "unique_genes": df['gene'].nunique(),
        "unique_variations": df['variation'].nunique(),
        "avg_text_length": df['text'].str.len().mean(),
        "median_text_length": df['text'].str.len().median(),
    }
    
    report_path = output_dir.parent / "artifacts" / "data_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"Saved dataset report to: {report_path}")
    logger.info(f"Dataset statistics:\n{json.dumps(report, indent=2)}")


def main():
    parser = argparse.ArgumentParser(
        description="Build train/val dataset from raw Kaggle files"
    )
    parser.add_argument(
        "--raw",
        type=Path,
        default=Path("data/raw"),
        help="Raw data directory (default: data/raw)"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/processed"),
        help="Output directory (default: data/processed)"
    )
    parser.add_argument(
        "--val-size",
        type=float,
        default=0.2,
        help="Validation split size (default: 0.2)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    
    args = parser.parse_args()
    build_dataset(args.raw, args.out, args.val_size, args.seed)


if __name__ == "__main__":
    main()
