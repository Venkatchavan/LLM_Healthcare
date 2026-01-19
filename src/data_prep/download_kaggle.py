# onco-variant-guard/src/data_prep/download_kaggle.py
"""
Download Kaggle dataset: msk-redefining-cancer-treatment
Requires kaggle.json in ~/.kaggle/ or %USERPROFILE%\.kaggle\
"""
import argparse
import subprocess
import sys
from pathlib import Path

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


def download_dataset(output_dir: Path):
    """
    Download Kaggle competition dataset.
    
    Args:
        output_dir: Directory to save downloaded files
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    competition_name = "msk-redefining-cancer-treatment"
    
    logger.info(f"Attempting to download {competition_name} dataset to {output_dir}")
    logger.info("="*70)
    
    # First check if files already exist
    variants_file = output_dir / "training_variants"
    text_file = output_dir / "training_text"
    
    if variants_file.exists() and text_file.exists():
        logger.info("✓ Dataset files already exist!")
        logger.info(f"  - {variants_file}")
        logger.info(f"  - {text_file}")
        logger.info("\nSkipping download. Delete these files if you want to re-download.")
        return
    
    # Try using Kaggle API programmatically
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
        
        logger.info("Attempting to use Kaggle API...")
        api = KaggleApi()
        api.authenticate()
        
        logger.info(f"✓ Kaggle API authenticated successfully!")
        logger.info(f"Downloading competition files for: {competition_name}")
        
        # Download competition files
        api.competition_download_files(competition_name, path=str(output_dir))
        
        logger.info("Download complete!")
        
        # Unzip files
        import zipfile
        zip_path = output_dir / f"{competition_name}.zip"
        
        if zip_path.exists():
            logger.info(f"Extracting {zip_path}...")
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(output_dir)
            logger.info("✓ Extraction complete!")
            zip_path.unlink()  # Remove zip file
        
        # List downloaded files
        logger.info("\n✓ Files in output directory:")
        for f in sorted(output_dir.iterdir()):
            logger.info(f"  - {f.name}")
        
        return
            
    except Exception as e:
        logger.warning(f"Kaggle API failed: {e}")
        logger.warning("This usually means kaggle.json is missing or invalid.")
        
    # If API fails, provide manual instructions
    logger.error("\n" + "="*70)
    logger.error("❌ KAGGLE API NOT AVAILABLE")
    logger.error("="*70)
    logger.error("\nTo use Kaggle API, you need credentials:")
    logger.error("\n1. Create a Kaggle account at: https://www.kaggle.com")
    logger.error("2. Go to: https://www.kaggle.com/settings/account")
    logger.error("3. Scroll to 'API' section")
    logger.error("4. Click 'Create New API Token'")
    logger.error("5. Save the downloaded kaggle.json file to:")
    logger.error(f"   Windows: C:\\Users\\<YourUsername>\\.kaggle\\kaggle.json")
    logger.error(f"   Linux/Mac: ~/.kaggle/kaggle.json")
    logger.error("\n" + "="*70)
    logger.error("ALTERNATIVE: MANUAL DOWNLOAD")
    logger.error("="*70)
    logger.error("\nIf you can't get API credentials, download manually:")
    logger.error(f"\n1. Visit: https://www.kaggle.com/c/{competition_name}/data")
    logger.error("2. Accept competition rules (click 'I Understand and Accept')")
    logger.error("3. Download these files:")
    logger.error("   - training_variants.zip")
    logger.error("   - training_text.zip")
    logger.error(f"4. Extract both files to: {output_dir.absolute()}")
    logger.error("5. Ensure you have these files:")
    logger.error(f"   - {output_dir.absolute() / 'training_variants'}")
    logger.error(f"   - {output_dir.absolute() / 'training_text'}")
    logger.error("\nAfter manual download, run the next step:")
    logger.error("  python -m src.data_prep.build_dataset --raw data/raw --out data/processed")
    logger.error("\n" + "="*70)
    
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Download Kaggle MSK cancer treatment dataset"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/raw"),
        help="Output directory (default: data/raw)"
    )
    
    args = parser.parse_args()
    download_dataset(args.out)


if __name__ == "__main__":
    main()
