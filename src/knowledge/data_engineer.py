# onco-variant-guard/src/knowledge/data_engineer.py
"""
Data Engineering Module
Extracts structured features from training data to build knowledge base.
Prevents hallucinations by working only with existing data patterns.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Set
from collections import Counter, defaultdict
import re
from sklearn.feature_extraction.text import TfidfVectorizer

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class DataEngineer:
    """
    Extract structured knowledge from training data.
    Builds feature matrix and metadata for neuro-symbolic reasoning.
    """
    
    def __init__(self, train_path: Path):
        """
        Initialize data engineer.
        
        Args:
            train_path: Path to train.csv
        """
        self.train_path = train_path
        self.df = None
        self.variants_db = {}
        self.class_patterns = {}
        self.feature_matrix = None
        
    def load_data(self):
        """Load training data."""
        logger.info(f"Loading data from {self.train_path}")
        self.df = pd.read_csv(self.train_path)
        logger.info(f"Loaded {len(self.df)} samples")
        logger.info(f"Classes: {sorted(self.df['label'].unique())}")
        
    def extract_variants_database(self) -> Dict:
        """
        Extract structured variant database.
        
        Returns:
            Dictionary mapping (gene, variation) -> metadata
        """
        logger.info("Extracting variants database...")
        
        variants_db = {}
        
        for idx, row in self.df.iterrows():
            key = (row['gene'], row['variation'])
            
            if key not in variants_db:
                variants_db[key] = {
                    'gene': row['gene'],
                    'variation': row['variation'],
                    'class': row['label'],
                    'sample_ids': [],
                    'text_excerpts': [],
                    'class_distribution': Counter()
                }
            
            # Add this sample
            variants_db[key]['sample_ids'].append(row['id'])
            variants_db[key]['class_distribution'][row['label']] += 1
            
            # Store text excerpt (first 500 chars)
            if len(variants_db[key]['text_excerpts']) < 3:
                text_sample = str(row['text'])[:500]
                variants_db[key]['text_excerpts'].append(text_sample)
        
        logger.info(f"Extracted {len(variants_db)} unique variants")
        
        # Add statistics
        for key, data in variants_db.items():
            data['occurrence_count'] = len(data['sample_ids'])
            data['primary_class'] = data['class_distribution'].most_common(1)[0][0]
            data['class_confidence'] = data['class_distribution'][data['primary_class']] / data['occurrence_count']
        
        self.variants_db = variants_db
        return variants_db
    
    def analyze_class_patterns(self) -> Dict:
        """
        Analyze text patterns for each class.
        Extract keywords and phrases that characterize each class.
        
        Returns:
            Dictionary mapping class -> characteristic patterns
        """
        logger.info("Analyzing class-specific patterns...")
        
        class_patterns = {}
        
        for class_id in sorted(self.df['label'].unique()):
            logger.info(f"  Analyzing Class {class_id}...")
            
            # Get all texts for this class
            class_df = self.df[self.df['label'] == class_id]
            
            # Extract common keywords using TF-IDF
            vectorizer = TfidfVectorizer(
                max_features=50,
                stop_words='english',
                ngram_range=(1, 3),
                min_df=2
            )
            
            texts = class_df['text'].fillna('').astype(str).tolist()
            
            if len(texts) > 0:
                try:
                    tfidf_matrix = vectorizer.fit_transform(texts)
                    feature_names = vectorizer.get_feature_names_out()
                    
                    # Get average TF-IDF score for each term
                    avg_scores = np.asarray(tfidf_matrix.mean(axis=0)).ravel()
                    top_indices = avg_scores.argsort()[-20:][::-1]
                    
                    top_keywords = [feature_names[i] for i in top_indices]
                    top_scores = [float(avg_scores[i]) for i in top_indices]
                    
                except Exception as e:
                    logger.warning(f"TF-IDF failed for class {class_id}: {e}")
                    top_keywords = []
                    top_scores = []
            else:
                top_keywords = []
                top_scores = []
            
            # Extract gene/variant statistics
            gene_counts = Counter(class_df['gene'])
            var_counts = Counter(class_df['variation'])
            
            class_patterns[class_id] = {
                'sample_count': len(class_df),
                'top_keywords': list(zip(top_keywords, top_scores)),
                'top_genes': gene_counts.most_common(10),
                'top_variations': var_counts.most_common(10),
                'avg_text_length': class_df['text'].str.len().mean(),
                'class_description': self._get_class_description(class_id)
            }
        
        self.class_patterns = class_patterns
        return class_patterns
    
    def _get_class_description(self, class_id: int) -> str:
        """Get standard description for each class."""
        descriptions = {
            1: "Likely Loss-of-function",
            2: "Likely Gain-of-function",
            3: "Neutral",
            4: "Likely Pathogenic",
            5: "Pathogenic",
            6: "Likely Benign",
            7: "Benign",
            8: "Uncertain Significance",
            9: "Uncertain Significance - Functional Studies Needed"
        }
        return descriptions.get(class_id, f"Class {class_id}")
    
    def extract_entities(self) -> Dict[str, Set[str]]:
        """
        Extract entities from text: Drugs, Cancer types, etc.
        
        Returns:
            Dictionary mapping entity_type -> set of entities
        """
        logger.info("Extracting entities from text...")
        
        entities = {
            'drugs': set(),
            'cancer_types': set(),
            'pathways': set(),
            'mutations': set()
        }
        
        # Common drug patterns (simplified - could be expanded)
        drug_patterns = [
            r'\b([A-Z][a-z]+mab)\b',  # Monoclonal antibodies
            r'\b([A-Z][a-z]+nib)\b',  # Kinase inhibitors
            r'\b(cisplatin|carboplatin|oxaliplatin)\b',
            r'\b(tamoxifen|paclitaxel|docetaxel)\b',
        ]
        
        # Cancer type patterns
        cancer_patterns = [
            r'\b(lung cancer|breast cancer|colon cancer|melanoma|leukemia|lymphoma)\b',
            r'\b(carcinoma|adenocarcinoma|sarcoma|glioma|neuroblastoma)\b',
        ]
        
        # Pathway patterns
        pathway_patterns = [
            r'\b(MAPK|PI3K|mTOR|Wnt|Hedgehog|Notch|JAK-STAT)\b',
            r'\b(apoptosis|cell cycle|DNA repair|angiogenesis)\b',
        ]
        
        all_text = ' '.join(self.df['text'].fillna('').astype(str))
        
        # Extract drugs
        for pattern in drug_patterns:
            matches = re.findall(pattern, all_text, re.IGNORECASE)
            entities['drugs'].update([m.lower() for m in matches])
        
        # Extract cancer types
        for pattern in cancer_patterns:
            matches = re.findall(pattern, all_text, re.IGNORECASE)
            entities['cancer_types'].update([m.lower() for m in matches])
        
        # Extract pathways
        for pattern in pathway_patterns:
            matches = re.findall(pattern, all_text, re.IGNORECASE)
            entities['pathways'].update([m.lower() for m in matches])
        
        # Extract mutations from variation column
        entities['mutations'] = set(self.df['variation'].unique())
        
        logger.info(f"Extracted entities:")
        logger.info(f"  Drugs: {len(entities['drugs'])}")
        logger.info(f"  Cancer types: {len(entities['cancer_types'])}")
        logger.info(f"  Pathways: {len(entities['pathways'])}")
        logger.info(f"  Mutations: {len(entities['mutations'])}")
        
        return entities
    
    def build_feature_matrix(self) -> Tuple[np.ndarray, List[str]]:
        """
        Build feature matrix for ML/analysis.
        
        Returns:
            (feature_matrix, feature_names)
        """
        logger.info("Building feature matrix...")
        
        features = []
        feature_names = []
        
        for idx, row in self.df.iterrows():
            row_features = []
            
            # Gene (one-hot encoded top genes)
            top_genes = self.df['gene'].value_counts().head(50).index
            gene_features = [1 if row['gene'] == g else 0 for g in top_genes]
            row_features.extend(gene_features)
            
            # Variation type features
            var = str(row['variation'])
            row_features.extend([
                1 if 'del' in var.lower() else 0,  # Deletion
                1 if 'ins' in var.lower() else 0,  # Insertion
                1 if 'dup' in var.lower() else 0,  # Duplication
                1 if 'fusion' in var.lower() else 0,  # Fusion
                1 if any(c.isdigit() for c in var) else 0,  # Has position
            ])
            
            # Text features
            text = str(row['text'])
            row_features.extend([
                len(text),  # Text length
                text.count('.'),  # Sentence count (approximate)
                text.lower().count('mutation'),
                text.lower().count('cancer'),
                text.lower().count('treatment'),
                text.lower().count('patient'),
            ])
            
            features.append(row_features)
        
        # Feature names
        feature_names = [f"gene_{g}" for g in top_genes]
        feature_names.extend(['has_deletion', 'has_insertion', 'has_duplication', 
                            'has_fusion', 'has_position'])
        feature_names.extend(['text_length', 'sentence_count', 'mutation_mentions',
                            'cancer_mentions', 'treatment_mentions', 'patient_mentions'])
        
        feature_matrix = np.array(features)
        self.feature_matrix = feature_matrix
        
        logger.info(f"Feature matrix shape: {feature_matrix.shape}")
        
        return feature_matrix, feature_names
    
    def save_knowledge_base(self, output_dir: Path):
        """
        Save extracted knowledge to JSON files.
        
        Args:
            output_dir: Directory to save knowledge base
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Saving knowledge base to {output_dir}")
        
        # Save variants database
        variants_json = {}
        for (gene, var), data in self.variants_db.items():
            key = f"{gene}_{var}"
            variants_json[key] = {
                'gene': data['gene'],
                'variation': data['variation'],
                'primary_class': int(data['primary_class']),
                'class_confidence': float(data['class_confidence']),
                'occurrence_count': int(data['occurrence_count']),
                'class_distribution': {int(k): int(v) for k, v in data['class_distribution'].items()},
                'text_excerpts': data['text_excerpts']
            }
        
        with open(output_dir / 'variants_database.json', 'w') as f:
            json.dump(variants_json, f, indent=2)
        logger.info(f"  Saved variants_database.json ({len(variants_json)} variants)")
        
        # Save class patterns
        class_patterns_json = {}
        for class_id, patterns in self.class_patterns.items():
            class_patterns_json[int(class_id)] = {
                'sample_count': int(patterns['sample_count']),
                'class_description': patterns['class_description'],
                'top_keywords': [(kw, float(score)) for kw, score in patterns['top_keywords']],
                'top_genes': [(gene, int(count)) for gene, count in patterns['top_genes']],
                'top_variations': [(var, int(count)) for var, count in patterns['top_variations']],
                'avg_text_length': float(patterns['avg_text_length'])
            }
        
        with open(output_dir / 'class_patterns.json', 'w') as f:
            json.dump(class_patterns_json, f, indent=2)
        logger.info(f"  Saved class_patterns.json ({len(class_patterns_json)} classes)")
        
        # Save summary
        summary = {
            'total_samples': int(len(self.df)),
            'unique_variants': len(self.variants_db),
            'unique_genes': int(self.df['gene'].nunique()),
            'classes': sorted([int(c) for c in self.df['label'].unique()]),
            'class_distribution': {int(k): int(v) for k, v in self.df['label'].value_counts().to_dict().items()}
        }
        
        with open(output_dir / 'data_summary.json', 'w') as f:
            json.dump(summary, f, indent=2)
        logger.info(f"  Saved data_summary.json")
        
        logger.info("✅ Knowledge base saved successfully")


def main():
    """Run data engineering pipeline."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Extract structured knowledge from training data")
    parser.add_argument('--data', type=Path, required=True, help='Path to train.csv')
    parser.add_argument('--out', type=Path, required=True, help='Output directory for knowledge base')
    
    args = parser.parse_args()
    
    # Initialize engineer
    engineer = DataEngineer(args.data)
    
    # Run pipeline
    engineer.load_data()
    engineer.extract_variants_database()
    engineer.analyze_class_patterns()
    engineer.extract_entities()
    engineer.build_feature_matrix()
    engineer.save_knowledge_base(args.out)
    
    logger.info("✅ Data engineering complete")


if __name__ == "__main__":
    main()
