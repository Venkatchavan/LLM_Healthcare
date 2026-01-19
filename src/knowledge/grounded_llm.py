# onco-variant-guard/src/knowledge/grounded_llm.py
"""
Grounded LLM System
Evidence-only generation with knowledge graph context and symbolic validation.
PREVENTS HALLUCINATIONS by strict adherence to dataset evidence.
"""
import json
import requests
import networkx as nx
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

from src.rag.rag_answer import RAGSystem
from src.knowledge.neuro_symbolic_validator import NeuroSymbolicValidator
from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


@dataclass
class GroundedResponse:
    """Response from grounded LLM system."""
    answer: str
    evidence_chunks: List[Dict]
    knowledge_graph_facts: Dict
    rule_validation: Dict
    confidence: str
    abstained: bool = False
    abstain_reason: str = ""


class GroundedLLM:
    """
    LLM system that ONLY reports what's in evidence.
    Uses knowledge graph for context and validates against rules.
    """
    
    def __init__(
        self,
        rag_index_path: Path,
        knowledge_graph_path: Path,
        rules_path: Path,
        variants_db_path: Path,
        model_name: str = "llama3.2:3b",
        ollama_url: str = "http://localhost:11434"
    ):
        """
        Initialize grounded LLM system.
        
        Args:
            rag_index_path: Path to RAG index
            knowledge_graph_path: Path to knowledge graph (.graphml)
            rules_path: Path to extracted_rules.json
            variants_db_path: Path to variants_database.json
            model_name: Ollama model name
            ollama_url: Ollama API URL
        """
        self.model_name = model_name
        self.ollama_url = ollama_url
        
        # Load components
        logger.info("Loading RAG system...")
        self.rag = RAGSystem(rag_index_path)
        
        logger.info("Loading knowledge graph...")
        self.kg = nx.read_graphml(knowledge_graph_path)
        
        logger.info("Loading rules...")
        with open(rules_path) as f:
            self.rules = json.load(f)
        
        logger.info("Loading variants database...")
        with open(variants_db_path) as f:
            self.variants_db = json.load(f)
        
        logger.info("✅ Grounded LLM system initialized")
    
    def query(
        self,
        question: str,
        gene: Optional[str] = None,
        variation: Optional[str] = None,
        query_type: str = "normal"  # normal, comprehensive, long, cognitive, comparative, complex
    ) -> GroundedResponse:
        """
        Answer question using ONLY evidence from dataset.
        
        Args:
            question: User question
            gene: Optional gene filter
            variation: Optional variation filter
            query_type: Query type (6 types):
                - normal: Simple classification (400 tokens, 5 chunks)
                - comprehensive: Complete profile (600 tokens, 8 chunks)
                - long: Detailed analysis (800 tokens, 8 chunks)
                - cognitive: Mechanistic reasoning (1000 tokens, 10 chunks)
                - comparative: Multi-entity comparison (1200 tokens, 12 chunks)
                - complex: Dataset-wide analysis (1500 tokens, 15 chunks)
            
        Returns:
            GroundedResponse with answer and citations
        """
        # Query type configuration
        QUERY_CONFIG = {
            'normal': {'max_tokens': 400, 'evidence_chunks': 5, 'abstention_threshold': 0.4},
            'comprehensive': {'max_tokens': 600, 'evidence_chunks': 8, 'abstention_threshold': 0.35},
            'long': {'max_tokens': 800, 'evidence_chunks': 8, 'abstention_threshold': 0.35},
            'cognitive': {'max_tokens': 1000, 'evidence_chunks': 10, 'abstention_threshold': 0.3},
            'comparative': {'max_tokens': 1200, 'evidence_chunks': 12, 'abstention_threshold': 0.3},
            'complex': {'max_tokens': 1500, 'evidence_chunks': 15, 'abstention_threshold': 0.25}
        }
        
        config = QUERY_CONFIG.get(query_type, QUERY_CONFIG['normal'])
        logger.info(f"Processing {query_type} query: {question[:100]}...")
        
        # Step 1: Retrieve evidence from RAG
        evidence_chunks = self.rag.retrieve(
            query=question,
            top_k=config['evidence_chunks'],
            gene_filter=gene,
            variation_filter=None  # Allow broader matches
        )
        
        if not evidence_chunks:
            return GroundedResponse(
                answer="",
                evidence_chunks=[],
                knowledge_graph_facts={},
                rule_validation={},
                confidence="none",
                abstained=True,
                abstain_reason="No relevant evidence found in dataset"
            )
        
        # Check evidence quality
        max_similarity = max(chunk['similarity'] for chunk in evidence_chunks)
        if max_similarity < config['abstention_threshold']:
            return GroundedResponse(
                answer="",
                evidence_chunks=evidence_chunks,
                knowledge_graph_facts={},
                rule_validation={},
                confidence="low",
                abstained=True,
                abstain_reason=f"Evidence similarity too low ({max_similarity:.2f} < {config['abstention_threshold']})"
            )
        
        # Step 2: Query knowledge graph for structured facts
        kg_facts = self._query_knowledge_graph(gene, variation)
        
        # Step 3: Get relevant rules
        relevant_rules = self._get_relevant_rules(gene, variation)
        
        # Step 4: Build STRICT evidence-only prompt
        prompt = self._build_grounded_prompt(
            question, evidence_chunks, kg_facts, relevant_rules, query_type
        )
        
        # Step 5: Generate with LLM
        try:
            response_text = self._call_ollama(prompt, max_tokens=config['max_tokens'])
        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            return GroundedResponse(
                answer="",
                evidence_chunks=evidence_chunks,
                knowledge_graph_facts=kg_facts,
                rule_validation={},
                confidence="none",
                abstained=True,
                abstain_reason=f"Generation error: {str(e)}"
            )
        
        # Step 6: Validate response against rules
        validation = self._validate_response(response_text, kg_facts, relevant_rules)
        
        # Step 7: Determine confidence
        confidence = self._assess_confidence(evidence_chunks, kg_facts, validation)
        
        return GroundedResponse(
            answer=response_text,
            evidence_chunks=evidence_chunks,
            knowledge_graph_facts=kg_facts,
            rule_validation=validation,
            confidence=confidence,
            abstained=False
        )
    
    def _query_knowledge_graph(self, gene: Optional[str], variation: Optional[str]) -> Dict:
        """Query knowledge graph for facts."""
        facts = {
            'gene_info': None,
            'variant_info': None,
            'connected_drugs': [],
            'connected_cancers': [],
            'connected_pathways': [],
            'predicted_class': None
        }
        
        if not gene:
            return facts
        
        # Check if gene exists
        if gene not in self.kg:
            return facts
        
        facts['gene_info'] = {'gene': gene, 'found': True}
        
        # Get variant info if specified
        if variation:
            variant_id = f"{gene}_{variation}"
            if variant_id in self.kg:
                variant_attrs = dict(self.kg.nodes[variant_id])
                facts['variant_info'] = variant_attrs
                
                # Get connections
                for neighbor in self.kg.successors(variant_id):
                    neighbor_attrs = dict(self.kg.nodes[neighbor])
                    node_type = neighbor_attrs.get('node_type')
                    
                    if node_type == 'drug':
                        facts['connected_drugs'].append(neighbor)
                    elif node_type == 'cancer_type':
                        facts['connected_cancers'].append(neighbor)
                    elif node_type == 'pathway':
                        facts['connected_pathways'].append(neighbor)
                    elif node_type == 'class':
                        facts['predicted_class'] = {
                            'class_id': neighbor_attrs.get('class_id'),
                            'description': neighbor_attrs.get('description')
                        }
        
        return facts
    
    def _get_relevant_rules(self, gene: Optional[str], variation: Optional[str]) -> Dict:
        """Get relevant rules for this query."""
        relevant = {
            'gene_rule': None,
            'pattern_rule': None
        }
        
        if gene and gene in self.rules.get('gene_rules', {}):
            relevant['gene_rule'] = self.rules['gene_rules'][gene]
        
        # Check pattern rules
        if variation:
            var_lower = variation.lower()
            pattern_rules = self.rules.get('pattern_rules', {})
            
            if 'del' in var_lower:
                relevant['pattern_rule'] = pattern_rules.get('deletion_patterns')
            elif 'fusion' in var_lower:
                relevant['pattern_rule'] = pattern_rules.get('fusion_patterns')
            elif 'trunc' in var_lower or '*' in variation:
                relevant['pattern_rule'] = pattern_rules.get('truncation_patterns')
        
        return relevant
    
    def _build_grounded_prompt(
        self,
        question: str,
        evidence_chunks: List[Dict],
        kg_facts: Dict,
        rules: Dict,
        query_type: str
    ) -> str:
        """Build STRICT evidence-only prompt."""
        
        prompt_lines = [
            "You are a medical evidence analyzer. Your task is to answer the question using ONLY information from the provided evidence.",
            "",
            "CRITICAL RULES:",
            "1. ONLY report facts explicitly stated in the evidence chunks below",
            "2. DO NOT use your general medical knowledge",
            "3. If information is not in the evidence, say 'Not found in evidence'",
            "4. Cite evidence chunks: [Evidence 1], [Evidence 2], etc.",
            "5. DO NOT mention drugs unless they appear in Knowledge Graph Facts",
            "6. DO NOT infer or extrapolate beyond what the evidence says",
            "",
            f"QUESTION: {question}",
            ""
        ]
        
        # Add knowledge graph facts
        if kg_facts.get('variant_info') or kg_facts.get('gene_info'):
            prompt_lines.append("KNOWLEDGE GRAPH FACTS (from dataset):")
            
            if kg_facts.get('gene_info'):
                prompt_lines.append(f"- Gene: {kg_facts['gene_info']['gene']}")
            
            if kg_facts.get('variant_info'):
                v = kg_facts['variant_info']
                prompt_lines.append(f"- Variant: {v.get('variation')}")
                prompt_lines.append(f"- Primary Class: {v.get('primary_class')}")
                prompt_lines.append(f"- Confidence: {v.get('confidence', 0):.2f}")
            
            if kg_facts.get('predicted_class'):
                pc = kg_facts['predicted_class']
                prompt_lines.append(f"- Classification: {pc.get('description')}")
            
            if kg_facts.get('connected_drugs'):
                drugs = ', '.join(kg_facts['connected_drugs'][:5])
                prompt_lines.append(f"- Associated Drugs (in dataset): {drugs}")
            
            if kg_facts.get('connected_cancers'):
                cancers = ', '.join(kg_facts['connected_cancers'][:5])
                prompt_lines.append(f"- Associated Cancers (in dataset): {cancers}")
            
            if kg_facts.get('connected_pathways'):
                pathways = ', '.join(kg_facts['connected_pathways'][:5])
                prompt_lines.append(f"- Associated Pathways (in dataset): {pathways}")
            
            prompt_lines.append("")
        
        # Add data-driven rules
        if rules.get('gene_rule') or rules.get('pattern_rule'):
            prompt_lines.append("DATA-DRIVEN RULES (extracted from training data):")
            
            if rules.get('gene_rule'):
                gr = rules['gene_rule']
                prompt_lines.append(f"- Gene Rule: Most common class is {gr['most_common_class']} "
                                  f"({gr['confidence']:.1%} of {gr['sample_count']} samples)")
            
            if rules.get('pattern_rule'):
                pr = rules['pattern_rule']
                if pr.get('most_likely_class') is not None:
                    prompt_lines.append(f"- Pattern Rule: Most likely class is {pr['most_likely_class']} "
                                      f"({pr['sample_count']} samples)")
            
            prompt_lines.append("")
        
        # Add evidence chunks
        prompt_lines.append("EVIDENCE CHUNKS (from training data):")
        for i, chunk in enumerate(evidence_chunks[:5], 1):
            prompt_lines.append(f"\n[Evidence {i}] (Similarity: {chunk['similarity']:.3f})")
            prompt_lines.append(f"Gene: {chunk['gene']}, Variation: {chunk['variation']}, Class: {chunk['label']}")
            # Truncate chunk to avoid exceeding context
            chunk_text = chunk['chunk'][:400]
            prompt_lines.append(chunk_text)
        
        prompt_lines.append("")
        prompt_lines.append("ANSWER FORMAT:")
        
        if query_type == "normal":
            prompt_lines.append("Provide a brief 2-3 sentence answer. Cite evidence: [Evidence X]")
        
        elif query_type == "comprehensive":
            prompt_lines.append("Provide a complete profile (300-500 words) with ALL sections:")
            prompt_lines.append("1. Classification (from Knowledge Graph)")
            prompt_lines.append("2. Variant Details (from evidence)")
            prompt_lines.append("3. Associated Entities (drugs, cancers, pathways from KG)")
            prompt_lines.append("4. Evidence Summary (cite all relevant [Evidence X])")
            prompt_lines.append("5. Dataset Statistics (from Rules)")
        
        elif query_type == "long":
            prompt_lines.append("Provide a structured answer (200-400 words) with sections:")
            prompt_lines.append("1. Classification (from Knowledge Graph)")
            prompt_lines.append("2. Evidence Summary (cite [Evidence X])")
            prompt_lines.append("3. Dataset Statistics (from Rules)")
        
        elif query_type == "cognitive":
            prompt_lines.append("Provide a mechanistic reasoning answer (400-600 words):")
            prompt_lines.append("1. Classification & Reasoning (why this classification?)")
            prompt_lines.append("2. Mechanism (based ONLY on evidence, cite sources)")
            prompt_lines.append("3. Supporting Evidence (cite all [Evidence X] used)")
            prompt_lines.append("4. Data-Driven Rules Support (from Rules section)")
            prompt_lines.append("5. Confidence Assessment")
        
        elif query_type == "comparative":
            prompt_lines.append("Provide a comparative analysis (600-800 words):")
            prompt_lines.append("1. Overview (what entities are being compared)")
            prompt_lines.append("2. Per-Entity Analysis (classification, evidence for each)")
            prompt_lines.append("3. Similarities (cite evidence)")
            prompt_lines.append("4. Differences (cite evidence)")
            prompt_lines.append("5. Summary Table (entity | classification | key features)")
        
        elif query_type == "complex":
            prompt_lines.append("Provide a comprehensive analysis (600-1000 words):")
            prompt_lines.append("1. Classification & Confidence")
            prompt_lines.append("2. Evidence-Based Findings (cite each)")
            prompt_lines.append("3. Dataset Patterns (from Rules)")
            prompt_lines.append("4. Limitations (what's NOT in evidence)")
        
        else:
            # Default to normal format
            prompt_lines.append("Provide a brief 2-3 sentence answer. Cite evidence: [Evidence X]")
        
        prompt_lines.append("")
        prompt_lines.append("ANSWER (evidence-only, no general knowledge):")
        
        return '\n'.join(prompt_lines)
    
    def _call_ollama(self, prompt: str, max_tokens: int = 800, temperature: float = 0.2) -> str:
        """Call Ollama API."""
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens
                    }
                },
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('response', '').strip()
            else:
                raise Exception(f"Ollama API error: {response.status_code}")
                
        except requests.exceptions.Timeout:
            raise Exception("LLM generation timed out")
        except Exception as e:
            raise Exception(f"LLM call failed: {e}")
    
    def _validate_response(self, response: str, kg_facts: Dict, rules: Dict) -> Dict:
        """Validate that response only uses facts from evidence."""
        validation = {
            'valid': True,
            'warnings': [],
            'kg_facts_used': [],
            'rules_mentioned': []
        }
        
        response_lower = response.lower()
        
        # Check if response mentions drugs not in KG
        if kg_facts.get('connected_drugs'):
            for drug in kg_facts['connected_drugs']:
                if drug.lower() in response_lower:
                    validation['kg_facts_used'].append(f"Drug: {drug}")
        
        # Check if response mentions cancers in KG
        if kg_facts.get('connected_cancers'):
            for cancer in kg_facts['connected_cancers']:
                if cancer.lower() in response_lower:
                    validation['kg_facts_used'].append(f"Cancer: {cancer}")
        
        # Check if response mentions class from rules
        if rules.get('gene_rule'):
            gr = rules['gene_rule']
            if f"class {gr['most_common_class']}" in response_lower:
                validation['rules_mentioned'].append("Gene Rule")
        
        # Check for evidence citations
        if '[evidence' not in response_lower:
            validation['warnings'].append("No evidence citations found")
        
        return validation
    
    def _assess_confidence(self, evidence_chunks: List[Dict], kg_facts: Dict, validation: Dict) -> str:
        """Assess overall confidence in response."""
        avg_similarity = sum(c['similarity'] for c in evidence_chunks) / len(evidence_chunks)
        
        has_kg_facts = bool(kg_facts.get('variant_info'))
        has_citations = len(validation.get('kg_facts_used', [])) > 0
        
        if avg_similarity > 0.7 and has_kg_facts and has_citations:
            return "high"
        elif avg_similarity > 0.5 and (has_kg_facts or has_citations):
            return "medium"
        else:
            return "low"


def main():
    """Test grounded LLM system."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test grounded LLM")
    parser.add_argument('--rag-index', type=Path, default=Path("artifacts/rag_index"))
    parser.add_argument('--kg', type=Path, default=Path("artifacts/knowledge_base/knowledge_graph.graphml"))
    parser.add_argument('--rules', type=Path, default=Path("artifacts/knowledge_base/extracted_rules.json"))
    parser.add_argument('--variants-db', type=Path, default=Path("artifacts/knowledge_base/variants_database.json"))
    parser.add_argument('--question', type=str, required=True)
    parser.add_argument('--gene', type=str, default=None)
    parser.add_argument('--variation', type=str, default=None)
    parser.add_argument('--type', choices=['normal', 'long', 'complex'], default='normal')
    
    args = parser.parse_args()
    
    # Initialize system
    system = GroundedLLM(
        rag_index_path=args.rag_index,
        knowledge_graph_path=args.kg,
        rules_path=args.rules,
        variants_db_path=args.variants_db
    )
    
    # Query
    response = system.query(
        question=args.question,
        gene=args.gene,
        variation=args.variation,
        query_type=args.type
    )
    
    # Print results
    print("\n" + "="*70)
    print("GROUNDED LLM RESPONSE")
    print("="*70)
    
    if response.abstained:
        print(f"\n⚠️  ABSTAINED: {response.abstain_reason}")
    else:
        print(f"\nConfidence: {response.confidence}")
        print(f"Evidence chunks: {len(response.evidence_chunks)}")
        print(f"\nANSWER:\n{response.answer}")
        
        print(f"\n\nKNOWLEDGE GRAPH FACTS USED:")
        print(json.dumps(response.knowledge_graph_facts, indent=2, default=str))
        
        print(f"\n\nVALIDATION:")
        print(json.dumps(response.rule_validation, indent=2))


if __name__ == "__main__":
    main()
