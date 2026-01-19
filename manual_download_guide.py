"""Quick guide for manual Kaggle dataset download"""

print("\n" + "="*70)
print("📥 MANUAL KAGGLE DOWNLOAD INSTRUCTIONS")
print("="*70)
print("\nSince you don't have Kaggle API credentials, here's how to download manually:")
print("\n📋 STEP-BY-STEP GUIDE:")
print("\n1. CREATE KAGGLE ACCOUNT (if you don't have one)")
print("   → Go to: https://www.kaggle.com")
print("   → Sign up with email or Google account")

print("\n2. ACCEPT COMPETITION RULES")
print("   → Visit: https://www.kaggle.com/c/msk-redefining-cancer-treatment/data")
print("   → Click 'I Understand and Accept' button")
print("   → This allows you to download the data")

print("\n3. DOWNLOAD THE FILES")
print("   You'll see these files on the page:")
print("   ✓ training_variants.zip")
print("   ✓ training_text.zip")
print("   ✓ test_variants.zip (optional)")
print("   ✓ test_text.zip (optional)")
print("\n   → Download training_variants.zip")
print("   → Download training_text.zip")

print("\n4. EXTRACT THE FILES")
print("   → Extract both ZIP files")
print("   → You should get:")
print("     - training_variants (CSV file, no extension)")
print("     - training_text (text file, no extension)")

print("\n5. PLACE IN PROJECT DIRECTORY")
print("   → Copy both extracted files to:")
print("     G:\\Hobby_projects\\LLM_Healthcare\\onco-variant-guard\\data\\raw\\")
print("\n   Final structure should be:")
print("     data/raw/training_variants")
print("     data/raw/training_text")

print("\n6. CONTINUE WITH PIPELINE")
print("   Once files are in place, run:")
print("   → python -m src.data_prep.build_dataset --raw data/raw --out data/processed")

print("\n" + "="*70)
print("💡 TIP: No API credentials needed for manual download!")
print("="*70)
print("\n✨ After downloading, you'll have ~3,300 training samples")
print("   with real cancer genomics data for 9 classes.\n")

# Check if files exist
import os
raw_dir = "data/raw"
if os.path.exists(f"{raw_dir}/training_variants") and os.path.exists(f"{raw_dir}/training_text"):
    print("✅ Files already exist! You can proceed to the next step.")
else:
    print("⏳ Waiting for you to download and place the files...")
    print(f"   Expected location: {os.path.abspath(raw_dir)}/")
