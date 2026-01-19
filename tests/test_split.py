# onco-variant-guard/tests/test_split.py
"""
Test stratified split functionality.
"""
import pytest
import pandas as pd
from sklearn.model_selection import train_test_split


def test_stratified_split():
    """Test that stratified split maintains class distribution."""
    # Create synthetic data with imbalanced classes
    data = []
    for label in range(9):
        # Different class sizes
        count = (label + 1) * 10
        for i in range(count):
            data.append({
                'id': len(data),
                'gene': f'GENE{label}',
                'variation': f'VAR{i}',
                'text': f'Text for label {label}',
                'label': label
            })
    
    df = pd.DataFrame(data)
    
    # Perform stratified split
    train_df, val_df = train_test_split(
        df,
        test_size=0.2,
        stratify=df['label'],
        random_state=42
    )
    
    # Check sizes
    assert len(train_df) + len(val_df) == len(df)
    assert len(val_df) == pytest.approx(len(df) * 0.2, abs=5)
    
    # Check class distribution is preserved
    for label in range(9):
        original_ratio = (df['label'] == label).sum() / len(df)
        train_ratio = (train_df['label'] == label).sum() / len(train_df)
        val_ratio = (val_df['label'] == label).sum() / len(val_df)
        
        # Ratios should be close
        assert train_ratio == pytest.approx(original_ratio, abs=0.05)
        assert val_ratio == pytest.approx(original_ratio, abs=0.05)


def test_stratified_split_no_overlap():
    """Test that train and val sets don't overlap."""
    data = []
    for label in range(9):
        for i in range(20):
            data.append({
                'id': len(data),
                'gene': f'GENE{label}',
                'variation': f'VAR{i}',
                'text': f'Text {len(data)}',
                'label': label
            })
    
    df = pd.DataFrame(data)
    
    train_df, val_df = train_test_split(
        df,
        test_size=0.2,
        stratify=df['label'],
        random_state=42
    )
    
    # Check no overlap in IDs
    train_ids = set(train_df['id'])
    val_ids = set(val_df['id'])
    
    assert len(train_ids.intersection(val_ids)) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
