# onco-variant-guard/src/knowledge/neuro_symbolic_validator.py
"""
Neuro-Symbolic Integration
Combines neural classifier (TF-IDF) with symbolic rules to validate predictions.
Prevents hallucinations by checking against data-driven rules.
"""
import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import joblib

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class NeuroSymbolicValidator:
    """
    Validates predictions using both neural and symbolic components.
    Neural: TF-IDF + Logistic Regression
    Symbolic: Extracted rules from data patterns
    """
    
    def __init__(
        self,
        classifier_path: Path,
        rules_path: Path,
        confidence_threshold: float = 0.5
    ):
        """
        Initialize validator.
        
        Args:
            classifier_path: Path to trained classifier (.joblib)
            rules_path: Path to extracted_rules.json
            confidence_threshold: Minimum confidence for predictions
        """
        self.classifier = None
        self.rules = None
        self.confidence_threshold = confidence_threshold
        
        self._load_classifier(classifier_path)
        self._load_rules(rules_path)
    
    def _load_classifier(self, path: Path):
        """Load trained TF-IDF classifier."""
        logger.info(f"Loading classifier from {path}")
        self.classifier = joblib.load(path)
        logger.info("✅ Classifier loaded")
    
    def _load_rules(self, path: Path):
        """Load extracted symbolic rules."""
        logger.info(f"Loading rules from {path}")
        with open(path) as f:
            self.rules = json.load(f)
        
        logger.info(f"✅ Loaded rules:")
        logger.info(f"  Gene rules: {len(self.rules.get('gene_rules', {}))}")
        logger.info(f"  Keyword rules: {len(self.rules.get('keyword_rules', {}))}")
        logger.info(f"  Pattern rules: {len(self.rules.get('pattern_rules', {}))}")
    
    def validate_prediction(
        self,
        gene: str,
        variation: str,
        text: str,
        neural_prediction: int,
        neural_confidence: float
    ) -> Dict:
        """
        Validate neural prediction against symbolic rules.
        
        Args:
            gene: Gene name
            variation: Variation name
            text: Evidence text
            neural_prediction: Class predicted by neural network
            neural_confidence: Confidence score
            
        Returns:
            Validation result with consensus prediction
        """
        # Get symbolic predictions
        gene_prediction = self._check_gene_rule(gene)
        pattern_prediction = self._check_pattern_rules(variation)
        keyword_prediction = self._check_keyword_rules(text)
        
        # Collect all predictions
        predictions = {
            'neural': {
                'class': neural_prediction,
                'confidence': neural_confidence,
                'source': 'TF-IDF Classifier'
            },
            'symbolic': {
                'gene_rule': gene_prediction,
                'pattern_rule': pattern_prediction,
                'keyword_rule': keyword_prediction
            }
        }
        
        # Check consistency
        symbolic_classes = [
            p['class'] for p in [gene_prediction, pattern_prediction, keyword_prediction]
            if p is not None
        ]
        
        conflicts = []
        if symbolic_classes:
            for sym_class in symbolic_classes:
                if sym_class != neural_prediction:
                    conflicts.append(sym_class)
        
        # Determine consensus
        if not conflicts:
            # Agreement - high confidence
            consensus = {
                'class': neural_prediction,
                'confidence': 'high',
                'agreement': 'full',
                'explanation': 'Neural prediction agrees with all applicable symbolic rules'
            }
        elif len(conflicts) <= 1 and neural_confidence > 0.7:
            # Minor conflict but neural is confident
            consensus = {
                'class': neural_prediction,
                'confidence': 'medium',
                'agreement': 'partial',
                'explanation': f'Neural prediction (conf={neural_confidence:.2f}) conflicts with some rules',
                'conflicts': conflicts
            }
        else:
            # Major conflict - use symbolic rule if available
            if symbolic_classes:
                most_common_symbolic = max(set(symbolic_classes), key=symbolic_classes.count)
                consensus = {
                    'class': most_common_symbolic,
                    'confidence': 'medium',
                    'agreement': 'symbolic_override',
                    'explanation': f'Symbolic rules override neural prediction (conflicts detected)',
                    'conflicts': [neural_prediction]
                }
            else:
                # No symbolic rules available
                consensus = {
                    'class': neural_prediction,
                    'confidence': 'low',
                    'agreement': 'neural_only',
                    'explanation': 'No applicable symbolic rules found, relying on neural prediction'
                }
        
        return {
            'predictions': predictions,
            'consensus': consensus,
            'has_conflicts': len(conflicts) > 0
        }
    
    def _check_gene_rule(self, gene: str) -> Optional[Dict]:
        """Check if gene has a rule."""
        gene_rules = self.rules.get('gene_rules', {})
        
        if gene in gene_rules:
            rule = gene_rules[gene]
            return {
                'class': rule['most_common_class'],
                'confidence': rule['confidence'],
                'sample_count': rule['sample_count'],
                'source': f'Gene Rule ({gene})'
            }
        return None
    
    def _check_pattern_rules(self, variation: str) -> Optional[Dict]:
        """Check if variation matches pattern rules."""
        pattern_rules = self.rules.get('pattern_rules', {})
        var_lower = variation.lower()
        
        # Check each pattern type
        if 'del' in var_lower or 'deletion' in var_lower:
            rule = pattern_rules.get('deletion_patterns', {})
        elif 'fusion' in var_lower:
            rule = pattern_rules.get('fusion_patterns', {})
        elif 'amp' in var_lower or 'amplification' in var_lower:
            rule = pattern_rules.get('amplification_patterns', {})
        elif 'trunc' in var_lower or '*' in variation:
            rule = pattern_rules.get('truncation_patterns', {})
        else:
            # Check for substitution pattern (e.g., V600E)
            import re
            if re.match(r'[A-Z]\d+[A-Z]', variation):
                rule = pattern_rules.get('substitution_patterns', {})
            else:
                return None
        
        if rule and rule.get('most_likely_class') is not None:
            return {
                'class': rule['most_likely_class'],
                'confidence': max(rule.get('class_distribution', {}).values()) if rule.get('class_distribution') else 0.5,
                'sample_count': rule.get('sample_count', 0),
                'source': 'Pattern Rule'
            }
        
        return None
    
    def _check_keyword_rules(self, text: str) -> Optional[Dict]:
        """Check if text contains keywords that predict a class."""
        keyword_rules = self.rules.get('keyword_rules', {})
        text_lower = text.lower()
        
        # Find matching keywords and their predictions
        matches = []
        for keyword, class_predictions in keyword_rules.items():
            if keyword.lower() in text_lower:
                for class_id, info in class_predictions.items():
                    matches.append({
                        'class': int(class_id),
                        'score': info['tfidf_score'],
                        'keyword': keyword
                    })
        
        if matches:
            # Return highest scoring match
            best_match = max(matches, key=lambda x: x['score'])
            return {
                'class': best_match['class'],
                'confidence': 0.6,  # Moderate confidence for keyword rules
                'source': f"Keyword Rule ('{best_match['keyword']}')"
            }
        
        return None
    
    def explain_validation(self, validation_result: Dict) -> str:
        """
        Generate human-readable explanation of validation.
        
        Args:
            validation_result: Result from validate_prediction()
            
        Returns:
            Formatted explanation string
        """
        lines = []
        lines.append("=" * 70)
        lines.append("NEURO-SYMBOLIC VALIDATION")
        lines.append("=" * 70)
        
        # Neural prediction
        neural = validation_result['predictions']['neural']
        lines.append(f"\n🤖 Neural Prediction:")
        lines.append(f"   Class: {neural['class']}")
        lines.append(f"   Confidence: {neural['confidence']:.3f}")
        
        # Symbolic predictions
        symbolic = validation_result['predictions']['symbolic']
        lines.append(f"\n📋 Symbolic Rules:")
        
        if symbolic['gene_rule']:
            gr = symbolic['gene_rule']
            lines.append(f"   Gene Rule: Class {gr['class']} "
                        f"(conf={gr['confidence']:.2f}, n={gr['sample_count']})")
        else:
            lines.append(f"   Gene Rule: Not found")
        
        if symbolic['pattern_rule']:
            pr = symbolic['pattern_rule']
            lines.append(f"   Pattern Rule: Class {pr['class']} "
                        f"(conf={pr['confidence']:.2f}, n={pr['sample_count']})")
        else:
            lines.append(f"   Pattern Rule: Not applicable")
        
        if symbolic['keyword_rule']:
            kr = symbolic['keyword_rule']
            lines.append(f"   Keyword Rule: Class {kr['class']} ({kr['source']})")
        else:
            lines.append(f"   Keyword Rule: No matches")
        
        # Consensus
        consensus = validation_result['consensus']
        lines.append(f"\n✅ CONSENSUS:")
        lines.append(f"   Final Class: {consensus['class']}")
        lines.append(f"   Confidence: {consensus['confidence']}")
        lines.append(f"   Agreement: {consensus['agreement']}")
        lines.append(f"   Explanation: {consensus['explanation']}")
        
        if validation_result['has_conflicts']:
            lines.append(f"\n⚠️  CONFLICTS DETECTED")
            if 'conflicts' in consensus:
                lines.append(f"   Conflicting predictions: {consensus['conflicts']}")
        
        return '\n'.join(lines)


def main():
    """Test neuro-symbolic validator."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test neuro-symbolic validation")
    parser.add_argument('--classifier', type=Path, required=True,
                       help='Path to classifier model')
    parser.add_argument('--rules', type=Path, required=True,
                       help='Path to extracted_rules.json')
    parser.add_argument('--gene', type=str, required=True,
                       help='Gene name')
    parser.add_argument('--variation', type=str, required=True,
                       help='Variation name')
    
    args = parser.parse_args()
    
    # Initialize validator
    validator = NeuroSymbolicValidator(args.classifier, args.rules)
    
    # Test with sample data
    sample_text = "This mutation shows loss of function in p53 pathway"
    
    # Simulate neural prediction (in real use, get from classifier)
    neural_pred = 0
    neural_conf = 0.75
    
    # Validate
    result = validator.validate_prediction(
        gene=args.gene,
        variation=args.variation,
        text=sample_text,
        neural_prediction=neural_pred,
        neural_confidence=neural_conf
    )
    
    # Print explanation
    print(validator.explain_validation(result))


if __name__ == "__main__":
    main()
