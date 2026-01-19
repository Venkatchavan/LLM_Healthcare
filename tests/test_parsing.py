# onco-variant-guard/tests/test_parsing.py
"""
Test training_text parsing functionality.
"""
import pytest
import tempfile
from pathlib import Path
import pandas as pd

from src.data_prep.build_dataset import parse_training_text


def test_parse_training_text_valid():
    """Test parsing valid training_text format."""
    # Create temporary file with test data
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
        f.write("1||This is the first text\n")
        f.write("2||This is the second text\n")
        f.write("3||Text with multiple words and punctuation!\n")
        temp_path = Path(f.name)
    
    try:
        # Parse
        df = parse_training_text(temp_path)
        
        # Assertions
        assert len(df) == 3
        assert 'id' in df.columns
        assert 'text' in df.columns
        assert df['id'].tolist() == [1, 2, 3]
        assert df.loc[0, 'text'] == "This is the first text"
        assert df.loc[2, 'text'] == "Text with multiple words and punctuation!"
    finally:
        temp_path.unlink()


def test_parse_training_text_with_pipes_in_text():
    """Test parsing when text contains || separator."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
        f.write("1||Text with || pipes in content\n")
        f.write("2||Another || text || with || many || pipes\n")
        temp_path = Path(f.name)
    
    try:
        df = parse_training_text(temp_path)
        
        # Should split only on FIRST ||
        assert len(df) == 2
        assert df.loc[0, 'text'] == "Text with || pipes in content"
        assert df.loc[1, 'text'] == "Another || text || with || many || pipes"
    finally:
        temp_path.unlink()


def test_parse_training_text_empty_lines():
    """Test parsing with empty lines."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
        f.write("1||First text\n")
        f.write("\n")
        f.write("2||Second text\n")
        f.write("   \n")
        f.write("3||Third text\n")
        temp_path = Path(f.name)
    
    try:
        df = parse_training_text(temp_path)
        
        # Empty lines should be skipped
        assert len(df) == 3
        assert df['id'].tolist() == [1, 2, 3]
    finally:
        temp_path.unlink()


def test_parse_training_text_invalid_id():
    """Test parsing with invalid ID (non-integer)."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
        f.write("1||Valid text\n")
        f.write("ABC||Invalid ID\n")
        f.write("2||Another valid text\n")
        temp_path = Path(f.name)
    
    try:
        df = parse_training_text(temp_path)
        
        # Invalid ID line should be skipped
        assert len(df) == 2
        assert df['id'].tolist() == [1, 2]
    finally:
        temp_path.unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
