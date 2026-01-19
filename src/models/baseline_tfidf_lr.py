# onco-variant-guard/src/models/baseline_tfidf_lr.py
"""
Baseline model: TF-IDF + Logistic Regression
Uses text, gene, and variation features.
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, classification_report, confusion_matrix
from sklearn.preprocessing import LabelEncoder
from scipy.sparse import hstack

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class BaselineModel:
    """TF-IDF + Logistic Regression baseline."""
    
    def __init__(self, max_features: int = 5000, seed: int = 42):
        self.max_features = max_features
        self.seed = seed
        
        self.text_vectorizer = TfidfVectorizer(
            max_features=max_features,
            stop_words='english',
            ngram_range=(1, 2),
            min_df=2
        )
        
        self.gene_encoder = LabelEncoder()
        self.variation_encoder = LabelEncoder()
        
        self.classifier = LogisticRegression(
            max_iter=1000,
            random_state=seed,
            solver='lbfgs',
            n_jobs=-1
        )
        
    def fit(self, df: pd.DataFrame):
        """
        Train the model.
        
        Args:
            df: DataFrame with columns: text, gene, variation, label
        """
        # Remove rows with missing or empty text
        before = len(df)
        df = df.dropna(subset=['text'])
        df = df[df['text'].astype(str).str.strip() != '']
        after = len(df)
        if before != after:
            logger.warning(f"Dropped {before - after} rows with missing/empty text during training")
        
        if len(df) == 0:
            raise ValueError("No valid training data after filtering")
        
        logger.info("Extracting features...")
        
        # Text features
        X_text = self.text_vectorizer.fit_transform(df['text'])
        logger.info(f"Text features shape: {X_text.shape}")
        
        # Gene features (one-hot via label encoding)
        genes_encoded = self.gene_encoder.fit_transform(df['gene'])
        X_gene = np.eye(len(self.gene_encoder.classes_))[genes_encoded]
        
        # Variation features (hashed to reduce dimensionality)
        variations_encoded = np.abs(df['variation'].apply(hash).values) % 1000
        X_variation = np.eye(1000)[variations_encoded]
        
        # Combine features
        from scipy.sparse import csr_matrix
        X_gene_sparse = csr_matrix(X_gene)
        X_variation_sparse = csr_matrix(X_variation)
        
        X = hstack([X_text, X_gene_sparse, X_variation_sparse])
        logger.info(f"Combined features shape: {X.shape}")
        
        # Train classifier
        y = df['label'].values
        logger.info(f"Training LogisticRegression on {len(y)} samples...")
        self.classifier.fit(X, y)
        logger.info("Training complete!")
        
    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """
        Predict labels.
        
        Args:
            df: DataFrame with columns: text, gene, variation
            
        Returns:
            Predicted labels
        """
        X = self._transform(df)
        return self.classifier.predict(X)
    
    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        """
        Predict probabilities.
        
        Args:
            df: DataFrame with columns: text, gene, variation
            
        Returns:
            Predicted probabilities
        """
        X = self._transform(df)
        return self.classifier.predict_proba(X)
    
    def _transform(self, df: pd.DataFrame):
        """Transform features for prediction."""
        # Handle missing or empty text
        df = df.copy()
        df = df.dropna(subset=['text'])
        df['text'] = df['text'].astype(str)
        df = df[df['text'].str.strip() != '']
        
        # Text features
        X_text = self.text_vectorizer.transform(df['text'])
        
        # Gene features
        genes_encoded = self.gene_encoder.transform(
            df['gene'].apply(lambda x: x if x in self.gene_encoder.classes_ else self.gene_encoder.classes_[0])
        )
        X_gene = np.eye(len(self.gene_encoder.classes_))[genes_encoded]
        
        # Variation features
        variations_encoded = np.abs(df['variation'].apply(hash).values) % 1000
        X_variation = np.eye(1000)[variations_encoded]
        
        # Combine
        from scipy.sparse import csr_matrix
        X_gene_sparse = csr_matrix(X_gene)
        X_variation_sparse = csr_matrix(X_variation)
        
        return hstack([X_text, X_gene_sparse, X_variation_sparse])
    
    def save(self, output_dir: Path):
        """Save model artifacts."""
        output_dir.mkdir(parents=True, exist_ok=True)
        model_path = output_dir / "model.joblib"
        
        joblib.dump({
            'text_vectorizer': self.text_vectorizer,
            'gene_encoder': self.gene_encoder,
            'variation_encoder': self.variation_encoder,
            'classifier': self.classifier,
            'max_features': self.max_features,
            'seed': self.seed
        }, model_path)
        
        logger.info(f"Saved model to: {model_path}")
    
    @classmethod
    def load(cls, output_dir: Path):
        """Load model artifacts."""
        model_path = output_dir / "model.joblib"
        data = joblib.load(model_path)
        
        model = cls(max_features=data['max_features'], seed=data['seed'])
        model.text_vectorizer = data['text_vectorizer']
        model.gene_encoder = data['gene_encoder']
        model.variation_encoder = data['variation_encoder']
        model.classifier = data['classifier']
        
        logger.info(f"Loaded model from: {model_path}")
        return model


def train_baseline(data_path: Path, output_dir: Path, max_features: int = 5000, seed: int = 42):
    """
    Train baseline model.
    
    Args:
        data_path: Path to train.csv
        output_dir: Directory to save model and metrics
        max_features: Max TF-IDF features
        seed: Random seed
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load data
    logger.info(f"Loading training data from {data_path}")
    df = pd.read_csv(data_path)
    logger.info(f"Loaded {len(df)} samples")
    
    # Train model
    model = BaselineModel(max_features=max_features, seed=seed)
    model.fit(df)
    
    # Save model
    model.save(output_dir)
    
    # Evaluate on training data (filter out rows with missing text to match predictions)
    logger.info("Evaluating on training data...")
    df_clean = df.dropna(subset=['text'])
    df_clean['text'] = df_clean['text'].astype(str)
    df_clean = df_clean[df_clean['text'].str.strip() != '']
    
    y_true = df_clean['label'].values
    y_pred = model.predict(df_clean)
    y_proba = model.predict_proba(df_clean)
    
    # Metrics
    accuracy = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average='macro')
    
    logger.info(f"Train Accuracy: {accuracy:.4f}")
    logger.info(f"Train Macro F1: {macro_f1:.4f}")
    
    # Classification report
    report = classification_report(y_true, y_pred, output_dict=True)
    report_path = output_dir / "train_classification_report.json"
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    logger.info(f"Saved classification report to: {report_path}")
    
    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred)
    cm_df = pd.DataFrame(cm)
    cm_path = output_dir / "train_confusion_matrix.csv"
    cm_df.to_csv(cm_path)
    logger.info(f"Saved confusion matrix to: {cm_path}")
    
    # Save metrics summary
    metrics = {
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "num_samples": len(df),
        "num_features": model.text_vectorizer.get_feature_names_out().shape[0],
    }
    
    metrics_path = output_dir / "train_metrics.json"
    with open(metrics_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    logger.info(f"Saved metrics to: {metrics_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Train baseline TF-IDF + LogisticRegression model"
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
        help="Output directory for model and metrics"
    )
    parser.add_argument(
        "--max-features",
        type=int,
        default=5000,
        help="Max TF-IDF features (default: 5000)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    
    args = parser.parse_args()
    train_baseline(args.data, args.out, args.max_features, args.seed)


if __name__ == "__main__":
    main()
