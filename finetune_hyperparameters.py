# Hyperparameter Fine-Tuning Script
# Tests different configurations for query types and selects optimal parameters

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.knowledge.grounded_llm import GroundedLLM
import time
import json
from itertools import product
from datetime import datetime

# Test queries for validation (2 per type for speed)
VALIDATION_QUERIES = {
    "normal": [
        {"query": "What class is TP53 mutations associated with?", "gene": "TP53", "variation": None},
        {"query": "Classification of EGFR mutations?", "gene": "EGFR", "variation": None}
    ],
    "comprehensive": [
        {"query": "Tell me everything about BRAF in the dataset", "gene": "BRAF", "variation": None},
        {"query": "Complete profile of KRAS mutations", "gene": "KRAS", "variation": None}
    ],
    "long": [
        {"query": "Describe EGFR L858R mutation clinical significance", "gene": "EGFR", "variation": "L858R"},
        {"query": "Detailed analysis of BRAF V600E mutation", "gene": "BRAF", "variation": "V600E"}
    ],
    "cognitive": [
        {"query": "Why is TP53 R175H classified as loss-of-function?", "gene": "TP53", "variation": "R175H"},
        {"query": "How does EGFR L858R affect protein function?", "gene": "EGFR", "variation": "L858R"}
    ],
    "comparative": [
        {"query": "Compare TP53 vs EGFR mutations", "gene": None, "variation": None},
        {"query": "Contrast BRAF vs KRAS mutations", "gene": None, "variation": None}
    ],
    "complex": [
        {"query": "Analyze mutation patterns across TP53, EGFR, BRAF", "gene": None, "variation": None},
        {"query": "Dataset-wide gene-drug relationships", "gene": None, "variation": None}
    ]
}

# Hyperparameter grid search space
TEMPERATURE_VALUES = [0.05, 0.1, 0.2]
EVIDENCE_CHUNKS_ADJUSTMENTS = [0, +2]  # Adjust from baseline
ABSTENTION_THRESHOLD_ADJUSTMENTS = [0, -0.05, -0.1]  # Adjust from baseline

# Baseline configs (from QUERY_CONFIG)
BASELINE_CONFIG = {
    'normal': {'max_tokens': 400, 'evidence_chunks': 5, 'abstention_threshold': 0.4},
    'comprehensive': {'max_tokens': 600, 'evidence_chunks': 8, 'abstention_threshold': 0.35},
    'long': {'max_tokens': 800, 'evidence_chunks': 8, 'abstention_threshold': 0.35},
    'cognitive': {'max_tokens': 1000, 'evidence_chunks': 10, 'abstention_threshold': 0.3},
    'comparative': {'max_tokens': 1200, 'evidence_chunks': 12, 'abstention_threshold': 0.3},
    'complex': {'max_tokens': 1500, 'evidence_chunks': 15, 'abstention_threshold': 0.25}
}

def test_configuration(llm, query_type, test_queries, temp, chunk_adjust, threshold_adjust):
    """
    Test a specific hyperparameter configuration.
    
    Returns:
        dict: Results with metrics
    """
    results = {
        "temperature": temp,
        "chunk_adjustment": chunk_adjust,
        "threshold_adjustment": threshold_adjust,
        "tests": 0,
        "passed": 0,
        "abstained": 0,
        "avg_time": 0,
        "total_time": 0,
        "avg_evidence": 0,
        "avg_confidence": 0
    }
    
    times = []
    evidences = []
    confidences = []
    
    # Update LLM temperature
    llm.temperature = temp
    
    # Calculate adjusted config
    base = BASELINE_CONFIG[query_type]
    adjusted_chunks = max(3, base['evidence_chunks'] + chunk_adjust)  # Min 3 chunks
    adjusted_threshold = max(0.1, min(0.5, base['abstention_threshold'] + threshold_adjust))  # 0.1-0.5 range
    
    # Temporarily patch the query config in the LLM
    original_config = llm.QUERY_CONFIG.get(query_type, BASELINE_CONFIG[query_type]).copy()
    llm.QUERY_CONFIG[query_type] = {
        'max_tokens': base['max_tokens'],
        'evidence_chunks': adjusted_chunks,
        'abstention_threshold': adjusted_threshold
    }
    
    try:
        for test in test_queries:
            results["tests"] += 1
            start = time.time()
            
            try:
                result = llm.query(
                    question=test['query'],
                    query_type=query_type,
                    gene=test['gene'],
                    variation=test['variation']
                )
                
                elapsed = time.time() - start
                times.append(elapsed)
                evidences.append(len(result.evidence_chunks))
                confidences.append(result.confidence)
                
                if result.abstained:
                    results["abstained"] += 1
                else:
                    # Basic validation: check if answer has content
                    if len(result.answer) > 50:
                        results["passed"] += 1
                
            except Exception as e:
                print(f"  [ERROR] Query failed: {str(e)[:100]}")
                elapsed = time.time() - start
                times.append(elapsed)
        
        # Calculate averages
        results["total_time"] = sum(times)
        results["avg_time"] = sum(times) / len(times) if times else 0
        results["avg_evidence"] = sum(evidences) / len(evidences) if evidences else 0
        results["avg_confidence"] = sum(confidences) / len(confidences) if confidences else 0
        
    finally:
        # Restore original config
        llm.QUERY_CONFIG[query_type] = original_config
    
    return results

def calculate_score(results):
    """
    Calculate a composite score for ranking configurations.
    
    Scoring criteria:
    - Pass rate (40%): Higher is better
    - Abstention rate (20%): Lower is better (but some abstention is OK)
    - Avg time (20%): Lower is better
    - Avg confidence (20%): Higher is better
    """
    if results["tests"] == 0:
        return 0
    
    pass_rate = results["passed"] / results["tests"]
    abstention_rate = results["abstained"] / results["tests"]
    avg_time_norm = min(1.0, 10.0 / (results["avg_time"] + 1))  # Normalize time (faster = higher)
    confidence = results["avg_confidence"]
    
    # Penalize high abstention (>30%) but allow some
    abstention_penalty = 1.0 if abstention_rate <= 0.3 else (1.0 - (abstention_rate - 0.3))
    
    score = (
        pass_rate * 0.4 +
        abstention_penalty * 0.2 +
        avg_time_norm * 0.2 +
        confidence * 0.2
    )
    
    return score

def finetune_query_type(llm, query_type, mode="quick"):
    """
    Fine-tune hyperparameters for a specific query type.
    
    Args:
        llm: GroundedLLM instance
        query_type: Query type to fine-tune
        mode: "quick" (few configs) or "full" (grid search)
    """
    print(f"\n{'=' * 70}")
    print(f"[FINETUNE] Query Type: {query_type.upper()}")
    print("=" * 70)
    
    test_queries = VALIDATION_QUERIES[query_type]
    print(f"Validation queries: {len(test_queries)}")
    
    # Generate configurations to test
    if mode == "quick":
        # Test only key configurations
        configs_to_test = [
            (0.1, 0, 0),      # Baseline
            (0.05, 0, 0),     # Lower temp
            (0.1, 2, 0),      # More chunks
            (0.1, 0, -0.05)   # Lower threshold
        ]
    else:  # full
        # Grid search
        configs_to_test = list(product(
            TEMPERATURE_VALUES,
            EVIDENCE_CHUNKS_ADJUSTMENTS,
            ABSTENTION_THRESHOLD_ADJUSTMENTS
        ))
    
    print(f"Configurations to test: {len(configs_to_test)}")
    print(f"Total evaluations: {len(configs_to_test) * len(test_queries)}")
    
    # Test all configurations
    all_results = []
    
    for i, (temp, chunk_adj, thresh_adj) in enumerate(configs_to_test, 1):
        print(f"\n[CONFIG {i}/{len(configs_to_test)}] temp={temp}, chunks_adj={chunk_adj:+d}, thresh_adj={thresh_adj:+.2f}")
        
        result = test_configuration(
            llm, query_type, test_queries,
            temp, chunk_adj, thresh_adj
        )
        
        score = calculate_score(result)
        result["score"] = score
        all_results.append(result)
        
        print(f"  Pass: {result['passed']}/{result['tests']}, " +
              f"Abstain: {result['abstained']}, " +
              f"Time: {result['avg_time']:.2f}s, " +
              f"Confidence: {result['avg_confidence']:.3f}, " +
              f"Score: {score:.3f}")
    
    # Find best configuration
    best = max(all_results, key=lambda x: x["score"])
    baseline = [r for r in all_results if r["temperature"] == 0.1 and 
                r["chunk_adjustment"] == 0 and r["threshold_adjustment"] == 0][0]
    
    print(f"\n[RESULTS] {query_type.upper()}")
    print(f"  Baseline score: {baseline['score']:.3f}")
    print(f"  Best score:     {best['score']:.3f}")
    print(f"  Improvement:    {(best['score'] - baseline['score']) / baseline['score'] * 100:+.1f}%")
    
    print(f"\n[OPTIMAL CONFIG] for {query_type.upper()}:")
    base = BASELINE_CONFIG[query_type]
    print(f"  Temperature: {best['temperature']}")
    print(f"  Evidence chunks: {base['evidence_chunks'] + best['chunk_adjustment']}")
    print(f"  Abstention threshold: {base['abstention_threshold'] + best['threshold_adjustment']:.2f}")
    print(f"  Avg response time: {best['avg_time']:.2f}s")
    print(f"  Pass rate: {best['passed']}/{best['tests']}")
    
    return {
        "query_type": query_type,
        "baseline": baseline,
        "best": best,
        "all_results": all_results
    }

def run_finetuning(mode="quick"):
    """
    Run hyperparameter fine-tuning for all query types.
    
    Args:
        mode: "quick" (4 configs per type) or "full" (grid search 18 configs per type)
    """
    print("=" * 70)
    print("[HYPERPARAMETER FINE-TUNING]")
    print("=" * 70)
    print(f"\nMode: {mode}")
    print(f"Strategy: {  'Quick validation (4 configs per type)' if mode == 'quick' else 'Full grid search (18 configs per type)'}")
    
    # Load system
    print("\n[INIT] Loading grounded LLM system...")
    llm = GroundedLLM(
        rag_index_path=Path("artifacts/rag_index"),
        knowledge_graph_path=Path("artifacts/knowledge_base/knowledge_graph.graphml"),
        rules_path=Path("artifacts/knowledge_base/extracted_rules.json"),
        variants_db_path=Path("artifacts/knowledge_base/variants_database.json")
    )
    
    # Fine-tune each query type
    results_by_type = {}
    
    for query_type in BASELINE_CONFIG.keys():
        try:
            results = finetune_query_type(llm, query_type, mode)
            results_by_type[query_type] = results
        except Exception as e:
            print(f"\n[ERROR] Failed to fine-tune {query_type}: {str(e)}")
            continue
    
    # Generate summary report
    print("\n" + "=" * 70)
    print("[FINAL REPORT] OPTIMAL CONFIGURATIONS")
    print("=" * 70)
    
    optimal_configs = {}
    
    for query_type, results in results_by_type.items():
        best = results["best"]
        base = BASELINE_CONFIG[query_type]
        
        optimal_config = {
            "max_tokens": base["max_tokens"],
            "evidence_chunks": base["evidence_chunks"] + best["chunk_adjustment"],
            "abstention_threshold": base["abstention_threshold"] + best["threshold_adjustment"],
            "temperature": best["temperature"]
        }
        
        optimal_configs[query_type] = optimal_config
        
        improvement = (best["score"] - results["baseline"]["score"]) / results["baseline"]["score"] * 100
        
        print(f"\n{query_type.upper()}:")
        print(f"  Config: tokens={optimal_config['max_tokens']}, " +
              f"chunks={optimal_config['evidence_chunks']}, " +
              f"threshold={optimal_config['abstention_threshold']:.2f}, " +
              f"temp={optimal_config['temperature']}")
        print(f"  Performance: score={best['score']:.3f} (improvement: {improvement:+.1f}%)")
        print(f"  Metrics: pass={best['passed']}/{best['tests']}, " +
              f"abstain={best['abstained']}, " +
              f"time={best['avg_time']:.2f}s")
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = Path(f"artifacts/finetuning_results_{timestamp}.json")
    
    with open(output_file, 'w') as f:
        json.dump({
            "timestamp": timestamp,
            "mode": mode,
            "optimal_configs": optimal_configs,
            "detailed_results": {
                qt: {
                    "baseline": r["baseline"],
                    "best": r["best"],
                    "improvement_percent": (r["best"]["score"] - r["baseline"]["score"]) / r["baseline"]["score"] * 100
                }
                for qt, r in results_by_type.items()
            }
        }, f, indent=2)
    
    print(f"\n[SAVE] Results saved to: {output_file}")
    
    # Print Python code to update grounded_llm.py
    print("\n" + "=" * 70)
    print("[CODE] UPDATE FOR grounded_llm.py")
    print("=" * 70)
    print("\nReplace QUERY_CONFIG dictionary with:")
    print("\nQUERY_CONFIG = {")
    for qt, cfg in optimal_configs.items():
        print(f"    '{qt}': {cfg},")
    print("}")
    
    print(f"\nAnd update default temperature:")
    # Find most common optimal temperature
    temps = [cfg['temperature'] for cfg in optimal_configs.values()]
    optimal_temp = max(set(temps), key=temps.count)
    print(f"self.temperature = {optimal_temp}  # Most common optimal temperature")
    
    return optimal_configs, results_by_type

if __name__ == "__main__":
    import sys
    
    mode = "quick"
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    
    print(f"\n[START] Hyperparameter fine-tuning in '{mode}' mode...")
    print(f"   - 'quick': 4 configs per type (24 total evaluations)")
    print(f"   - 'full': 18 configs per type (108 total evaluations)\n")
    
    optimal_configs, results = run_finetuning(mode)
    
    print("\n[DONE] Fine-tuning complete!")
