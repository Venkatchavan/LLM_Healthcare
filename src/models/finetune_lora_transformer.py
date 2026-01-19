# onco-variant-guard/src/models/finetune_lora_transformer.py
"""
Fine-tune transformer model with LoRA for cancer variant classification.
Uses Hugging Face Transformers + PEFT.
Requires GPU for practical training.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import numpy as np
import torch
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    DataCollatorWithPadding,
    EarlyStoppingCallback
)
from peft import LoraConfig, get_peft_model, TaskType
from sklearn.metrics import accuracy_score, f1_score
from datasets import Dataset

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


def prepare_dataset(df: pd.DataFrame, tokenizer, max_length: int = 512):
    """
    Prepare dataset for transformer training.
    
    Args:
        df: DataFrame with columns: gene, variation, text, label
        tokenizer: Tokenizer instance
        max_length: Max sequence length
        
    Returns:
        Hugging Face Dataset
    """
    # Combine gene, variation, and text
    df['input_text'] = df.apply(
        lambda row: f"Gene: {row['gene']} | Variation: {row['variation']} | Evidence: {row['text'][:2000]}",
        axis=1
    )
    
    # Tokenize
    def tokenize_function(examples):
        return tokenizer(
            examples['input_text'],
            truncation=True,
            max_length=max_length,
            padding=False  # Will be done by data collator
        )
    
    dataset = Dataset.from_pandas(df[['input_text', 'label']])
    dataset = dataset.map(tokenize_function, batched=True, remove_columns=['input_text'])
    dataset = dataset.rename_column('label', 'labels')
    
    return dataset


def compute_metrics(eval_pred):
    """Compute metrics for evaluation."""
    predictions, labels = eval_pred
    predictions = np.argmax(predictions, axis=1)
    
    accuracy = accuracy_score(labels, predictions)
    macro_f1 = f1_score(labels, predictions, average='macro')
    
    return {
        'accuracy': accuracy,
        'macro_f1': macro_f1
    }


def finetune_transformer(
    train_path: Path,
    val_path: Path,
    output_dir: Path,
    model_name: str = "allenai/scibert_scivocab_uncased",
    epochs: int = 3,
    batch_size: int = 8,
    learning_rate: float = 2e-4,
    max_length: int = 512,
    seed: int = 42
):
    """
    Fine-tune transformer with LoRA.
    
    Args:
        train_path: Path to train.csv
        val_path: Path to val.csv
        output_dir: Output directory
        model_name: Hugging Face model name
        epochs: Number of epochs
        batch_size: Batch size
        learning_rate: Learning rate
        max_length: Max sequence length
        seed: Random seed
    """
    # Check CUDA availability
    if not torch.cuda.is_available():
        logger.warning("CUDA not available! Transformer training requires GPU.")
        logger.warning("Skipping fine-tuning. Use baseline model or run on GPU-enabled environment.")
        logger.info("To run on GPU: Install PyTorch with CUDA support")
        logger.info("  pip install torch --index-url https://download.pytorch.org/whl/cu118")
        return
    
    logger.info(f"Using device: cuda")
    logger.info(f"GPU: {torch.cuda.get_device_name(0)}")
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Set seed
    torch.manual_seed(seed)
    np.random.seed(seed)
    
    # Load data
    logger.info(f"Loading data from {train_path} and {val_path}")
    train_df = pd.read_csv(train_path)
    val_df = pd.read_csv(val_path)
    
    logger.info(f"Train samples: {len(train_df)}, Val samples: {len(val_df)}")
    
    num_labels = train_df['label'].nunique()
    logger.info(f"Number of classes: {num_labels}")
    
    # Load tokenizer and model
    logger.info(f"Loading model: {model_name}")
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=num_labels,
        problem_type="single_label_classification"
    )
    
    # Configure LoRA
    lora_config = LoraConfig(
        task_type=TaskType.SEQ_CLS,
        r=16,
        lora_alpha=32,
        lora_dropout=0.1,
        target_modules=["query", "value"]
    )
    
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    
    # Prepare datasets
    logger.info("Tokenizing datasets...")
    train_dataset = prepare_dataset(train_df, tokenizer, max_length)
    val_dataset = prepare_dataset(val_df, tokenizer, max_length)
    
    # Data collator
    data_collator = DataCollatorWithPadding(tokenizer=tokenizer)
    
    # Training arguments
    training_args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=learning_rate,
        weight_decay=0.01,
        warmup_steps=100,
        logging_dir=str(output_dir / "logs"),
        logging_steps=50,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        greater_is_better=True,
        fp16=True,
        report_to="none",
        seed=seed
    )
    
    # Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        tokenizer=tokenizer,
        data_collator=data_collator,
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)]
    )
    
    # Train
    logger.info("Starting training...")
    train_result = trainer.train()
    
    # Save model
    logger.info("Saving model...")
    trainer.save_model(str(output_dir / "best_model"))
    tokenizer.save_pretrained(str(output_dir / "best_model"))
    
    # Save metrics
    metrics = train_result.metrics
    metrics_path = output_dir / "train_metrics.json"
    with open(metrics_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    logger.info(f"Saved training metrics to: {metrics_path}")
    
    # Evaluate
    logger.info("Evaluating on validation set...")
    eval_results = trainer.evaluate()
    
    eval_path = output_dir / "eval_metrics.json"
    with open(eval_path, 'w') as f:
        json.dump(eval_results, f, indent=2)
    logger.info(f"Saved evaluation metrics to: {eval_path}")
    logger.info(f"Validation Accuracy: {eval_results['eval_accuracy']:.4f}")
    logger.info(f"Validation Macro F1: {eval_results['eval_macro_f1']:.4f}")
    
    logger.info("Fine-tuning complete!")


def main():
    parser = argparse.ArgumentParser(
        description="Fine-tune transformer with LoRA for variant classification"
    )
    parser.add_argument(
        "--data",
        type=Path,
        required=True,
        help="Path to train.csv"
    )
    parser.add_argument(
        "--val",
        type=Path,
        required=True,
        help="Path to val.csv"
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output directory"
    )
    parser.add_argument(
        "--model",
        type=str,
        default="allenai/scibert_scivocab_uncased",
        help="Hugging Face model name (default: allenai/scibert_scivocab_uncased)"
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=3,
        help="Number of epochs (default: 3)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=8,
        help="Batch size (default: 8)"
    )
    parser.add_argument(
        "--lr",
        type=float,
        default=2e-4,
        help="Learning rate (default: 2e-4)"
    )
    parser.add_argument(
        "--max-length",
        type=int,
        default=512,
        help="Max sequence length (default: 512)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    
    args = parser.parse_args()
    
    finetune_transformer(
        args.data,
        args.val,
        args.out,
        args.model,
        args.epochs,
        args.batch_size,
        args.lr,
        args.max_length,
        args.seed
    )


if __name__ == "__main__":
    main()
