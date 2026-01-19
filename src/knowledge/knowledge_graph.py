# onco-variant-guard/src/knowledge/knowledge_graph.py
"""
Knowledge Graph Construction from Existing Data
Builds structured graph: Genes → Variants → Treatments → Outcomes
NO external data - only from training dataset to prevent hallucinations.
"""
import json
import pandas as pd
import networkx as nx
from pathlib import Path
from typing import Dict, List, Set, Tuple
from collections import Counter
import re

from src.utils.logging_utils import setup_logger

logger = setup_logger(__name__)


class KnowledgeGraphBuilder:
    """
    Build knowledge graph from training data only.
    Structure: Gene --has_variant--> Variant --associated_with--> Cancer/Drug --predicts--> Class
    """
    
    def __init__(self, train_data_path: Path, knowledge_base_dir: Path):
        """
        Initialize graph builder.
        
        Args:
            train_data_path: Path to train.csv
            knowledge_base_dir: Path to knowledge base JSON files
        """
        self.train_path = train_data_path
        self.kb_dir = knowledge_base_dir
        self.graph = nx.MultiDiGraph()
        self.df = None
        self.variants_db = None
        
    def load_data(self):
        """Load training data and knowledge base."""
        logger.info(f"Loading data from {self.train_path}")
        self.df = pd.read_csv(self.train_path)
        
        logger.info(f"Loading knowledge base from {self.kb_dir}")
        with open(self.kb_dir / 'variants_database.json') as f:
            self.variants_db = json.load(f)
        
        logger.info(f"Loaded {len(self.df)} samples, {len(self.variants_db)} variants")
    
    def build_gene_variant_relationships(self):
        """Build Gene --has_variant--> Variant edges."""
        logger.info("Building gene-variant relationships...")
        
        edge_count = 0
        for variant_key, data in self.variants_db.items():
            gene = data['gene']
            variant = data['variation']
            
            # Add nodes
            self.graph.add_node(gene, node_type='gene')
            self.graph.add_node(f"{gene}_{variant}", node_type='variant',
                              gene=gene, variation=variant,
                              primary_class=data['primary_class'],
                              confidence=data['class_confidence'])
            
            # Add edge
            self.graph.add_edge(gene, f"{gene}_{variant}", 
                              relation='has_variant',
                              occurrence_count=data['occurrence_count'])
            edge_count += 1
        
        logger.info(f"Added {edge_count} gene-variant relationships")
    
    def extract_and_link_entities(self):
        """Extract entities from text and link to variants."""
        logger.info("Extracting and linking entities...")
        
        # Extract drugs
        drug_patterns = [
            r'\b([A-Z][a-z]+mab)\b',  # Antibodies
            r'\b([A-Z][a-z]+nib)\b',  # Kinase inhibitors
            r'\b(cisplatin|carboplatin|oxaliplatin|paclitaxel|docetaxel|tamoxifen|5-FU|gemcitabine)\b',
        ]
        
        # Extract cancer types
        cancer_patterns = [
            r'\b(lung cancer|breast cancer|colorectal cancer|colon cancer|melanoma|leukemia|lymphoma|glioma)\b',
            r'\b(adenocarcinoma|carcinoma|sarcoma|neuroblastoma|medulloblastoma)\b',
        ]
        
        # Extract pathways
        pathway_patterns = [
            r'\b(MAPK|PI3K|mTOR|Wnt|Hedgehog|Notch|JAK-STAT|p53)\b',
            r'\b(cell cycle|apoptosis|DNA repair|angiogenesis|proliferation)\b',
        ]
        
        entity_links = {
            'variant_drug': [],
            'variant_cancer': [],
            'variant_pathway': []
        }
        
        for idx, row in self.df.iterrows():
            variant_id = f"{row['gene']}_{row['variation']}"
            text = str(row['text']).lower()
            
            # Find drugs in text
            for pattern in drug_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for drug in set(matches):
                    drug_name = drug.lower()
                    self.graph.add_node(drug_name, node_type='drug')
                    entity_links['variant_drug'].append((variant_id, drug_name))
            
            # Find cancer types
            for pattern in cancer_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for cancer in set(matches):
                    cancer_name = cancer.lower()
                    self.graph.add_node(cancer_name, node_type='cancer_type')
                    entity_links['variant_cancer'].append((variant_id, cancer_name))
            
            # Find pathways
            for pattern in pathway_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for pathway in set(matches):
                    pathway_name = pathway.lower()
                    self.graph.add_node(pathway_name, node_type='pathway')
                    entity_links['variant_pathway'].append((variant_id, pathway_name))
        
        # Add edges with weights (co-occurrence counts)
        for link_type, links in entity_links.items():
            link_counts = Counter(links)
            for (variant, entity), count in link_counts.items():
                if variant in self.graph and entity in self.graph:
                    relation = link_type.replace('variant_', 'mentions_')
                    self.graph.add_edge(variant, entity, 
                                      relation=relation,
                                      co_occurrence_count=count)
        
        logger.info(f"Linked entities:")
        logger.info(f"  Variant-Drug: {len(set(entity_links['variant_drug']))} unique")
        logger.info(f"  Variant-Cancer: {len(set(entity_links['variant_cancer']))} unique")
        logger.info(f"  Variant-Pathway: {len(set(entity_links['variant_pathway']))} unique")
    
    def add_class_nodes(self):
        """Add class outcome nodes and link variants to classes."""
        logger.info("Adding class outcome nodes...")
        
        class_descriptions = {
            0: "Class 0: Likely Loss-of-function",
            1: "Class 1: Likely Gain-of-function",
            2: "Class 2: Neutral",
            3: "Class 3: Likely Pathogenic",
            4: "Class 4: Pathogenic",
            5: "Class 5: Likely Benign",
            6: "Class 6: Benign",
            7: "Class 7: Uncertain Significance",
            8: "Class 8: Uncertain - Functional Studies Needed"
        }
        
        edge_count = 0
        for class_id, description in class_descriptions.items():
            # Add class node
            self.graph.add_node(f"class_{class_id}", 
                              node_type='class',
                              class_id=class_id,
                              description=description)
            
            # Link variants to this class
            for variant_key, data in self.variants_db.items():
                variant_id = f"{data['gene']}_{data['variation']}"
                
                if data['primary_class'] == class_id:
                    self.graph.add_edge(variant_id, f"class_{class_id}",
                                      relation='predicts',
                                      confidence=data['class_confidence'])
                    edge_count += 1
        
        logger.info(f"Added {len(class_descriptions)} class nodes, {edge_count} prediction edges")
    
    def compute_statistics(self) -> Dict:
        """Compute graph statistics."""
        logger.info("Computing graph statistics...")
        
        node_types = {}
        for node, attrs in self.graph.nodes(data=True):
            node_type = attrs.get('node_type', 'unknown')
            node_types[node_type] = node_types.get(node_type, 0) + 1
        
        relation_types = {}
        for u, v, attrs in self.graph.edges(data=True):
            relation = attrs.get('relation', 'unknown')
            relation_types[relation] = relation_types.get(relation, 0) + 1
        
        stats = {
            'total_nodes': self.graph.number_of_nodes(),
            'total_edges': self.graph.number_of_edges(),
            'node_types': node_types,
            'relation_types': relation_types,
            'density': nx.density(self.graph),
            'is_directed': self.graph.is_directed()
        }
        
        return stats
    
    def query_variant(self, gene: str, variation: str) -> Dict:
        """
        Query knowledge graph for a variant.
        Returns all connected information.
        
        Args:
            gene: Gene name
            variation: Variation name
            
        Returns:
            Dictionary with variant information and connections
        """
        variant_id = f"{gene}_{variation}"
        
        if variant_id not in self.graph:
            return {'found': False, 'message': f'Variant {variant_id} not in knowledge graph'}
        
        # Get node attributes
        variant_attrs = dict(self.graph.nodes[variant_id])
        
        # Get connected nodes
        connections = {
            'drugs': [],
            'cancer_types': [],
            'pathways': [],
            'predicted_class': None
        }
        
        for neighbor in self.graph.successors(variant_id):
            neighbor_attrs = dict(self.graph.nodes[neighbor])
            neighbor_type = neighbor_attrs.get('node_type')
            
            if neighbor_type == 'drug':
                connections['drugs'].append(neighbor)
            elif neighbor_type == 'cancer_type':
                connections['cancer_types'].append(neighbor)
            elif neighbor_type == 'pathway':
                connections['pathways'].append(neighbor)
            elif neighbor_type == 'class':
                connections['predicted_class'] = {
                    'class_id': neighbor_attrs.get('class_id'),
                    'description': neighbor_attrs.get('description')
                }
        
        return {
            'found': True,
            'variant_id': variant_id,
            'attributes': variant_attrs,
            'connections': connections
        }
    
    def query_gene(self, gene: str) -> Dict:
        """Query all variants for a gene."""
        if gene not in self.graph:
            return {'found': False, 'message': f'Gene {gene} not in knowledge graph'}
        
        variants = []
        for neighbor in self.graph.successors(gene):
            neighbor_attrs = dict(self.graph.nodes[neighbor])
            if neighbor_attrs.get('node_type') == 'variant':
                variants.append({
                    'variant_id': neighbor,
                    'variation': neighbor_attrs.get('variation'),
                    'primary_class': neighbor_attrs.get('primary_class'),
                    'confidence': neighbor_attrs.get('confidence')
                })
        
        return {
            'found': True,
            'gene': gene,
            'variant_count': len(variants),
            'variants': variants
        }
    
    def save_graph(self, output_path: Path):
        """Save knowledge graph to file."""
        logger.info(f"Saving knowledge graph to {output_path}")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save as GraphML (preserves attributes)
        nx.write_graphml(self.graph, str(output_path))
        
        # Also save summary as JSON
        summary = {
            'statistics': self.compute_statistics(),
            'sample_queries': {
                'TP53': self.query_gene('TP53') if 'TP53' in self.graph else None,
                'EGFR': self.query_gene('EGFR') if 'EGFR' in self.graph else None
            }
        }
        
        summary_path = output_path.parent / 'knowledge_graph_summary.json'
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2, default=str)
        
        logger.info("✅ Knowledge graph saved successfully")
    
    def print_summary(self):
        """Print graph summary."""
        stats = self.compute_statistics()
        
        print("\n" + "="*70)
        print("🔗 KNOWLEDGE GRAPH SUMMARY")
        print("="*70)
        print(f"\nTotal Nodes: {stats['total_nodes']}")
        print(f"Total Edges: {stats['total_edges']}")
        print(f"Graph Density: {stats['density']:.4f}")
        
        print("\n📊 Node Types:")
        for node_type, count in sorted(stats['node_types'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {node_type}: {count}")
        
        print("\n🔗 Relation Types:")
        for relation, count in sorted(stats['relation_types'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {relation}: {count}")
        
        # Sample queries
        print("\n🔍 Sample Queries:")
        for gene in ['TP53', 'EGFR', 'BRCA1']:
            if gene in self.graph:
                result = self.query_gene(gene)
                print(f"  {gene}: {result['variant_count']} variants")


def main():
    """Run knowledge graph construction."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Build knowledge graph from training data")
    parser.add_argument('--train-data', type=Path, required=True, help='Path to train.csv')
    parser.add_argument('--kb-dir', type=Path, required=True, help='Knowledge base directory')
    parser.add_argument('--out', type=Path, required=True, help='Output GraphML file')
    
    args = parser.parse_args()
    
    # Initialize builder
    builder = KnowledgeGraphBuilder(args.train_data, args.kb_dir)
    
    # Build graph
    builder.load_data()
    builder.build_gene_variant_relationships()
    builder.extract_and_link_entities()
    builder.add_class_nodes()
    builder.save_graph(args.out)
    builder.print_summary()
    
    logger.info("✅ Knowledge graph construction complete")


if __name__ == "__main__":
    main()
