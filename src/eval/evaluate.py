# onco-variant-guard/src/eval/evaluate.py
"""
Evaluate a trained model on validation/test data.
"""
import argparse
import json
from pathlib import Path

import pandas as pd
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

from src.models.baseline_tfidf_lr import BaselineModel
from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


def evaluate_model(data_path: Path, model_dir: Path, output_path: Path = None):
    """
    Evaluate model on given data.
    
    Args:
        data_path: Path to CSV file with test data
        model_dir: Directory containing saved model
        output_path: Optional path to save evaluation results
    """
    # Load data
    logger.info(f"Loading data from {data_path}")
    df = pd.read_csv(data_path)
    logger.info(f"Loaded {len(df)} samples")
    
    # Load model
    logger.info(f"Loading model from {model_dir}")
    model = BaselineModel.load(model_dir)
    
    # Filter out rows with missing/empty text (same as training)
    df_clean = df.dropna(subset=['text']).copy()
    df_clean['text'] = df_clean['text'].astype(str)
    df_clean = df_clean[df_clean['text'].str.strip() != '']
    
    if len(df_clean) < len(df):
        logger.warning(f"Dropped {len(df) - len(df_clean)} rows with missing/empty text")
    
    # Predict
    logger.info("Making predictions...")
    y_true = df_clean['label'].values
    y_pred = model.predict(df_clean)
    y_proba = model.predict_proba(df_clean)
    
    # Compute metrics
    accuracy = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average='macro')
    weighted_f1 = f1_score(y_true, y_pred, average='weighted')
    
    logger.info(f"\n{'='*50}")
    logger.info(f"Evaluation Results")
    logger.info(f"{'='*50}")
    logger.info(f"Accuracy:     {accuracy:.4f}")
    logger.info(f"Macro F1:     {macro_f1:.4f}")
    logger.info(f"Weighted F1:  {weighted_f1:.4f}")
    logger.info(f"{'='*50}\n")
    
    # Classification report
    report = classification_report(y_true, y_pred, output_dict=True)
    
    logger.info("Per-class metrics:")
    for class_id in sorted([k for k in report.keys() if k.isdigit()]):
        metrics = report[class_id]
        logger.info(f"  Class {class_id}: P={metrics['precision']:.3f}, R={metrics['recall']:.3f}, F1={metrics['f1-score']:.3f}")
    
    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred)
    
    # Save results
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        results = {
            "accuracy": accuracy,
            "macro_f1": macro_f1,
            "weighted_f1": weighted_f1,
            "num_samples": len(df),
            "classification_report": report
        }
        
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)
        logger.info(f"Saved evaluation results to: {output_path}")
        
        # Save confusion matrix
        cm_path = output_path.parent / "confusion_matrix.csv"
        cm_df = pd.DataFrame(cm)
        cm_df.to_csv(cm_path)
        logger.info(f"Saved confusion matrix to: {cm_path}")
        
        # Save predictions (use df_clean since we dropped rows with missing text)
        pred_path = output_path.parent / "predictions.csv"
        pred_df = df_clean.copy()
        pred_df['predicted_label'] = y_pred
        pred_df['confidence'] = y_proba.max(axis=1)
        pred_df.to_csv(pred_path, index=False)
        logger.info(f"Saved predictions to: {pred_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate trained model on validation/test data"
    )
    parser.add_argument(
        "--data",
        type=Path,
        required=True,
        help="Path to CSV file with test data"
    )
    parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="Directory containing saved model"
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Path to save evaluation results (optional)"
    )
    
    args = parser.parse_args()
    evaluate_model(args.data, args.model, args.out)


if __name__ == "__main__":
    main()
