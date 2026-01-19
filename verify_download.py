"""Verify Kaggle dataset download"""
import os
from pathlib import Path

print("\n🔍 Checking for Kaggle dataset files...\n")

raw_dir = Path("data/raw")
variants_file = raw_dir / "training_variants"
text_file = raw_dir / "training_text"

status = []

# Check variants file
if variants_file.exists():
    size = variants_file.stat().st_size
    print(f"✅ training_variants found ({size:,} bytes)")
    status.append(True)
else:
    print(f"❌ training_variants NOT found")
    print(f"   Expected at: {variants_file.absolute()}")
    status.append(False)

# Check text file
if text_file.exists():
    size = text_file.stat().st_size
    print(f"✅ training_text found ({size:,} bytes)")
    status.append(True)
else:
    print(f"❌ training_text NOT found")
    print(f"   Expected at: {text_file.absolute()}")
    status.append(False)

print()

if all(status):
    print("🎉 All files present! You can now run:")
    print("   python -m src.data_prep.build_dataset --raw data/raw --out data/processed")
    print()
    
    # Try to count lines
    try:
        with open(variants_file) as f:
            variant_lines = sum(1 for _ in f)
        print(f"📊 Dataset info: ~{variant_lines-1} training samples (excluding header)")
    except:
        pass
else:
    print("⚠️  Missing files. Please follow the manual download guide:")
    print("   python manual_download_guide.py")
    print()
