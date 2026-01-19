# onco-variant-guard/Makefile
.PHONY: setup data baseline rag test clean

setup:
	pip install --upgrade pip
	pip install -r requirements.txt

data:
	python -m src.data_prep.download_kaggle --out data/raw
	python -m src.data_prep.build_dataset --raw data/raw --out data/processed

baseline:
	python -m src.models.baseline_tfidf_lr --data data/processed/train.csv --out artifacts/baseline
	python -m src.eval.evaluate --data data/processed/val.csv --model artifacts/baseline --out artifacts/baseline/eval.json

rag:
	python -m src.rag.build_index --data data/processed/train.csv --out artifacts/rag_index

test:
	pytest tests/ -v

clean:
	rm -rf data/processed/* artifacts/*
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
