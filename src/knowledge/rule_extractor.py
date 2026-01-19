# onco-variant-guard/src/knowledge/rule_extractor.py
"""
Automatic Rule Extraction from Data Patterns
Builds decision rules to prevent hallucinations - only uses patterns found in data.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Any
from collections import Counter
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.feature_extraction.text import TfidfVectorizer
import re

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class RuleExtractor:
    """
    Extract decision rules from data patterns automatically.
    No manual rules - all extracted from actual data statistics.
    """
    
    def __init__(self, knowledge_base_dir: Path):
        """
        Initialize rule extractor.
        
        Args:
            knowledge_base_dir: Directory with knowledge base JSON files
        """
        self.kb_dir = knowledge_base_dir
        self.variants_db = None
        self.class_patterns = None
        self.rules = {
            'gene_rules': {},
            'keyword_rules': {},
            'pattern_rules': {},
            'decision_tree': None
        }
        
    def load_knowledge_base(self):
        """Load knowledge base files."""
        logger.info(f"Loading knowledge base from {self.kb_dir}")
        
        with open(self.kb_dir / 'variants_database.json') as f:
            self.variants_db = json.load(f)
        
        with open(self.kb_dir / 'class_patterns.json') as f:
            self.class_patterns = json.load(f)
        
        logger.info(f"Loaded {len(self.variants_db)} variants, {len(self.class_patterns)} classes")
    
    def extract_gene_rules(self) -> Dict:
        """
        Extract rules: Which genes are associated with which classes?
        Only based on data frequency.
        
        Returns:
            Dictionary mapping gene -> likely classes
        """
        logger.info("Extracting gene-based rules...")
        
        gene_rules = {}
        
        # Group by gene
        gene_class_counts = {}
        for variant_key, data in self.variants_db.items():
            gene = data['gene']
            primary_class = data['primary_class']
            confidence = data['class_confidence']
            
            if gene not in gene_class_counts:
                gene_class_counts[gene] = Counter()
            
            gene_class_counts[gene][primary_class] += 1
        
        # Create rules
        for gene, class_counts in gene_class_counts.items():
            total = sum(class_counts.values())
            
            # Get top classes with their frequencies
            top_classes = class_counts.most_common(3)
            
            gene_rules[gene] = {
                'most_common_class': top_classes[0][0],
                'class_probabilities': {
                    cls: count / total for cls, count in class_counts.items()
                },
                'sample_count': total,
                'confidence': top_classes[0][1] / total if total > 0 else 0
            }
        
        logger.info(f"Extracted rules for {len(gene_rules)} genes")
        
        self.rules['gene_rules'] = gene_rules
        return gene_rules
    
    def extract_keyword_rules(self) -> Dict:
        """
        Extract rules: Which keywords predict which classes?
        Based on TF-IDF patterns from class_patterns.
        
        Returns:
            Dictionary mapping keyword -> likely classes
        """
        logger.info("Extracting keyword-based rules...")
        
        keyword_rules = {}
        
        for class_id, patterns in self.class_patterns.items():
            class_id = int(class_id)
            
            # Get top keywords for this class
            for keyword, score in patterns['top_keywords'][:10]:  # Top 10 keywords
                if keyword not in keyword_rules:
                    keyword_rules[keyword] = {}
                
                keyword_rules[keyword][class_id] = {
                    'tfidf_score': score,
                    'class_description': patterns['class_description']
                }
        
        logger.info(f"Extracted {len(keyword_rules)} keyword rules")
        
        self.rules['keyword_rules'] = keyword_rules
        return keyword_rules
    
    def extract_pattern_rules(self) -> Dict:
        """
        Extract mutation pattern rules.
        E.g., Deletions → Class X, Fusions → Class Y
        
        Returns:
            Dictionary of pattern-based rules
        """
        logger.info("Extracting mutation pattern rules...")
        
        pattern_rules = {
            'deletion_patterns': Counter(),
            'fusion_patterns': Counter(),
            'amplification_patterns': Counter(),
            'truncation_patterns': Counter(),
            'substitution_patterns': Counter()
        }
        
        for variant_key, data in self.variants_db.items():
            variation = data['variation'].lower()
            primary_class = data['primary_class']
            
            # Detect patterns
            if 'del' in variation or 'deletion' in variation:
                pattern_rules['deletion_patterns'][primary_class] += 1
            
            if 'fusion' in variation:
                pattern_rules['fusion_patterns'][primary_class] += 1
            
            if 'amp' in variation or 'amplification' in variation:
                pattern_rules['amplification_patterns'][primary_class] += 1
            
            if 'trunc' in variation or '*' in variation:
                pattern_rules['truncation_patterns'][primary_class] += 1
            
            # Substitution (e.g., V600E, R175H)
            if re.match(r'[A-Z]\d+[A-Z]', data['variation']):
                pattern_rules['substitution_patterns'][primary_class] += 1
        
        # Convert to probabilities
        for pattern_type, class_counts in pattern_rules.items():
            total = sum(class_counts.values())
            if total > 0:
                pattern_rules[pattern_type] = {
                    'class_distribution': {cls: count / total for cls, count in class_counts.items()},
                    'sample_count': total,
                    'most_likely_class': class_counts.most_common(1)[0][0] if class_counts else None
                }
            else:
                pattern_rules[pattern_type] = {
                    'class_distribution': {},
                    'sample_count': 0,
                    'most_likely_class': None
                }
        
        logger.info(f"Extracted {len(pattern_rules)} mutation pattern rules")
        
        self.rules['pattern_rules'] = pattern_rules
        return pattern_rules
    
    def build_decision_tree(self, train_data_path: Path, max_depth: int = 5) -> Dict:
        """
        Build interpretable decision tree from features.
        Extract human-readable rules.
        
        Args:
            train_data_path: Path to train.csv
            max_depth: Maximum tree depth
            
        Returns:
            Dictionary with decision tree and extracted rules
        """
        logger.info(f"Building decision tree (max_depth={max_depth})...")
        
        # Load data
        df = pd.read_csv(train_data_path)
        
        # Create simple features
        features = []
        feature_names = []
        
        # Gene encoding (top 20 genes)
        top_genes = df['gene'].value_counts().head(20).index.tolist()
        for gene in top_genes:
            features.append((df['gene'] == gene).astype(int).values)
            feature_names.append(f"gene_is_{gene}")
        
        # Variation pattern features
        features.append(df['variation'].str.contains('del|deletion', case=False, na=False).astype(int).values)
        feature_names.append('has_deletion')
        
        features.append(df['variation'].str.contains('fusion', case=False, na=False).astype(int).values)
        feature_names.append('has_fusion')
        
        features.append(df['variation'].str.contains('amp|amplification', case=False, na=False).astype(int).values)
        feature_names.append('has_amplification')
        
        features.append(df['variation'].str.contains('trunc|\*', case=False, na=False).astype(int).values)
        feature_names.append('has_truncation')
        
        # Text features (simplified)
        features.append((df['text'].str.len() > 5000).astype(int).values)
        feature_names.append('long_text')
        
        features.append(df['text'].str.contains('pathogenic', case=False, na=False).astype(int).values)
        feature_names.append('mentions_pathogenic')
        
        features.append(df['text'].str.contains('benign', case=False, na=False).astype(int).values)
        feature_names.append('mentions_benign')
        
        features.append(df['text'].str.contains('loss.?of.?function', case=False, na=False).astype(int).values)
        feature_names.append('mentions_lof')
        
        features.append(df['text'].str.contains('gain.?of.?function', case=False, na=False).astype(int).values)
        feature_names.append('mentions_gof')
        
        X = np.column_stack(features)
        y = df['label'].values
        
        logger.info(f"Feature matrix shape: {X.shape}")
        
        # Train decision tree
        dt = DecisionTreeClassifier(
            max_depth=max_depth,
            min_samples_split=50,
            min_samples_leaf=20,
            random_state=42
        )
        
        dt.fit(X, y)
        
        # Get accuracy
        train_acc = dt.score(X, y)
        logger.info(f"Decision tree training accuracy: {train_acc:.3f}")
        
        # Extract text rules
        tree_rules_text = export_text(dt, feature_names=feature_names)
        
        # Convert to structured rules
        rules_list = self._parse_decision_tree_rules(dt, feature_names)
        
        decision_tree_info = {
            'accuracy': float(train_acc),
            'depth': int(dt.get_depth()),
            'n_leaves': int(dt.get_n_leaves()),
            'rules_text': tree_rules_text,
            'rules_structured': rules_list,
            'feature_importances': {
                name: float(importance) 
                for name, importance in zip(feature_names, dt.feature_importances_)
                if importance > 0.01
            }
        }
        
        self.rules['decision_tree'] = decision_tree_info
        
        logger.info(f"Decision tree: {dt.get_n_leaves()} leaves, depth {dt.get_depth()}")
        logger.info(f"Extracted {len(rules_list)} interpretable rules")
        
        return decision_tree_info
    
    def _parse_decision_tree_rules(self, dt, feature_names: List[str]) -> List[Dict]:
        """Extract structured rules from decision tree."""
        tree = dt.tree_
        rules = []
        
        def recurse(node, depth, conditions):
            if tree.feature[node] != -2:  # Not a leaf
                feature = feature_names[tree.feature[node]]
                threshold = tree.threshold[node]
                
                # Left branch (feature <= threshold)
                left_conditions = conditions + [(feature, '<=', threshold)]
                recurse(tree.children_left[node], depth + 1, left_conditions)
                
                # Right branch (feature > threshold)
                right_conditions = conditions + [(feature, '>', threshold)]
                recurse(tree.children_right[node], depth + 1, right_conditions)
            else:
                # Leaf node - extract rule
                value = tree.value[node]
                predicted_class = np.argmax(value)
                samples = tree.n_node_samples[node]
                confidence = value[0][predicted_class] / samples
                
                rules.append({
                    'conditions': conditions,
                    'predicted_class': int(predicted_class),
                    'confidence': float(confidence),
                    'samples': int(samples)
                })
        
        recurse(0, 0, [])
        
        # Sort by confidence and samples
        rules.sort(key=lambda r: (r['confidence'], r['samples']), reverse=True)
        
        return rules[:50]  # Top 50 rules
    
    def save_rules(self, output_path: Path):
        """Save extracted rules to JSON."""
        logger.info(f"Saving rules to {output_path}")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert numpy types to native Python types for JSON serialization
        def convert_types(obj):
            if isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {k: convert_types(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_types(item) for item in obj]
            else:
                return obj
        
        rules_json = convert_types(self.rules)
        
        with open(output_path, 'w') as f:
            json.dump(rules_json, f, indent=2)
        
        logger.info("✅ Rules saved successfully")
    
    def print_summary(self):
        """Print summary of extracted rules."""
        print("\n" + "="*70)
        print("📋 EXTRACTED RULES SUMMARY")
        print("="*70)
        
        print(f"\n🧬 Gene Rules: {len(self.rules.get('gene_rules', {}))}")
        if self.rules.get('gene_rules'):
            top_genes = sorted(
                self.rules['gene_rules'].items(),
                key=lambda x: x[1]['sample_count'],
                reverse=True
            )[:5]
            for gene, info in top_genes:
                print(f"  {gene}: Class {info['most_common_class']} "
                      f"({info['confidence']:.1%} confidence, {info['sample_count']} samples)")
        
        print(f"\n🔑 Keyword Rules: {len(self.rules.get('keyword_rules', {}))}")
        if self.rules.get('keyword_rules'):
            sample_keywords = list(self.rules['keyword_rules'].keys())[:5]
            for kw in sample_keywords:
                classes = self.rules['keyword_rules'][kw]
                top_class = max(classes.items(), key=lambda x: x[1]['tfidf_score'])
                print(f"  '{kw}': Class {top_class[0]} ({top_class[1]['class_description']})")
        
        print(f"\n🧪 Pattern Rules:")
        if self.rules.get('pattern_rules'):
            for pattern, info in self.rules['pattern_rules'].items():
                if info['most_likely_class'] is not None:
                    print(f"  {pattern}: Class {info['most_likely_class']} "
                          f"({info['sample_count']} samples)")
        
        print(f"\n🌳 Decision Tree:")
        if self.rules.get('decision_tree'):
            dt_info = self.rules['decision_tree']
            print(f"  Accuracy: {dt_info['accuracy']:.3f}")
            print(f"  Depth: {dt_info['depth']}")
            print(f"  Leaves: {dt_info['n_leaves']}")
            print(f"  Rules: {len(dt_info.get('rules_structured', []))}")
            
            print("\n  Top Features:")
            for feat, imp in sorted(dt_info['feature_importances'].items(), 
                                   key=lambda x: x[1], reverse=True)[:5]:
                print(f"    {feat}: {imp:.3f}")


def main():
    """Run rule extraction pipeline."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Extract decision rules from data patterns")
    parser.add_argument('--kb-dir', type=Path, required=True, 
                       help='Knowledge base directory')
    parser.add_argument('--train-data', type=Path, required=True,
                       help='Path to train.csv')
    parser.add_argument('--out', type=Path, required=True,
                       help='Output JSON file for rules')
    parser.add_argument('--tree-depth', type=int, default=5,
                       help='Maximum decision tree depth')
    
    args = parser.parse_args()
    
    # Initialize extractor
    extractor = RuleExtractor(args.kb_dir)
    
    # Run pipeline
    extractor.load_knowledge_base()
    extractor.extract_gene_rules()
    extractor.extract_keyword_rules()
    extractor.extract_pattern_rules()
    extractor.build_decision_tree(args.train_data, max_depth=args.tree_depth)
    extractor.save_rules(args.out)
    extractor.print_summary()
    
    logger.info("✅ Rule extraction complete")


if __name__ == "__main__":
    main()
