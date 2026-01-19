# Test Suite: All 6 Query Types with Fine-Tuning
# Tests NORMAL, COMPREHENSIVE, LONG, COGNITIVE, COMPARATIVE, COMPLEX

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.knowledge.grounded_llm import GroundedLLM
import time

# Test cases for all 6 query types
TEST_CASES = {
    "normal": [
        {
            "id": "normal_1",
            "query": "What class is TP53 mutations associated with?",
            "gene": "TP53",
            "variation": None
        },
        {
            "id": "normal_2",
            "query": "What is the classification of BRCA1 mutations?",
            "gene": "BRCA1",
            "variation": None
        },
        {
            "id": "normal_3",
            "query": "Classification of EGFR mutations?",
            "gene": "EGFR",
            "variation": None
        },
        {
            "id": "normal_4",
            "query": "What class is BRAF V600E?",
            "gene": "BRAF",
            "variation": "V600E"
        },
        {
            "id": "normal_5",
            "query": "Is KRAS G12D pathogenic?",
            "gene": "KRAS",
            "variation": "G12D"
        }
    ],
    "comprehensive": [
        {
            "id": "comprehensive_1",
            "query": "Tell me everything about TP53 mutations in the dataset",
            "gene": "TP53",
            "variation": None
        },
        {
            "id": "comprehensive_2",
            "query": "Complete profile of EGFR mutations",
            "gene": "EGFR",
            "variation": None
        },
        {
            "id": "comprehensive_3",
            "query": "Summarize all knowledge about BRAF",
            "gene": "BRAF",
            "variation": None
        },
        {
            "id": "comprehensive_4",
            "query": "What do we know about PIK3CA mutations?",
            "gene": "PIK3CA",
            "variation": None
        },
        {
            "id": "comprehensive_5",
            "query": "Full overview of KRAS mutations",
            "gene": "KRAS",
            "variation": None
        }
    ],
    "long": [
        {
            "id": "long_1",
            "query": "Describe EGFR L858R mutation clinical significance and associated treatments",
            "gene": "EGFR",
            "variation": "L858R"
        },
        {
            "id": "long_2",
            "query": "What are the characteristics of PTEN mutations and their clinical implications?",
            "gene": "PTEN",
            "variation": None
        },
        {
            "id": "long_3",
            "query": "Detailed analysis of BRAF V600E mutation and treatment options",
            "gene": "BRAF",
            "variation": "V600E"
        },
        {
            "id": "long_4",
            "query": "Clinical significance and therapeutic implications of TP53 R175H",
            "gene": "TP53",
            "variation": "R175H"
        },
        {
            "id": "long_5",
            "query": "Describe KRAS G12C mutation and available therapies",
            "gene": "KRAS",
            "variation": "G12C"
        }
    ],
    "cognitive": [
        {
            "id": "cognitive_1",
            "query": "Why is TP53 R175H classified as loss-of-function? Explain the mechanism.",
            "gene": "TP53",
            "variation": "R175H"
        },
        {
            "id": "cognitive_2",
            "query": "How does EGFR L858R mutation affect protein function and why is it oncogenic?",
            "gene": "EGFR",
            "variation": "L858R"
        },
        {
            "id": "cognitive_3",
            "query": "Explain why BRAF V600E is classified as activating and its mechanism of action",
            "gene": "BRAF",
            "variation": "V600E"
        },
        {
            "id": "cognitive_4",
            "query": "What is the reasoning behind PTEN mutations being loss-of-function?",
            "gene": "PTEN",
            "variation": None
        },
        {
            "id": "cognitive_5",
            "query": "Why are KRAS codon 12 mutations classified as activating?",
            "gene": "KRAS",
            "variation": "G12D"
        }
    ],
    "comparative": [
        {
            "id": "comparative_1",
            "query": "Compare TP53 vs EGFR mutations in terms of classification patterns",
            "gene": None,
            "variation": None
        },
        {
            "id": "comparative_2",
            "query": "Contrast BRAF vs KRAS mutations: classification and clinical implications",
            "gene": None,
            "variation": None
        },
        {
            "id": "comparative_3",
            "query": "Compare EGFR L858R vs EGFR exon 19 deletions",
            "gene": "EGFR",
            "variation": None
        },
        {
            "id": "comparative_4",
            "query": "Differences between TP53 missense vs truncating mutations",
            "gene": "TP53",
            "variation": None
        },
        {
            "id": "comparative_5",
            "query": "Compare PIK3CA vs PTEN mutations in pathway context",
            "gene": None,
            "variation": None
        }
    ],
    "complex": [
        {
            "id": "complex_1",
            "query": "Analyze mutation patterns across TP53, EGFR, BRAF, KRAS, and PIK3CA",
            "gene": None,
            "variation": None
        },
        {
            "id": "complex_2",
            "query": "What are the relationships between gene mutations, drugs, and cancer types in the dataset?",
            "gene": None,
            "variation": None
        },
        {
            "id": "complex_3",
            "query": "Compare classification distribution across top 5 genes in dataset",
            "gene": None,
            "variation": None
        },
        {
            "id": "complex_4",
            "query": "Analyze cross-gene pathway patterns and clinical implications",
            "gene": None,
            "variation": None
        },
        {
            "id": "complex_5",
            "query": "Dataset-wide analysis: which genes are most actionable with targeted therapies?",
            "gene": None,
            "variation": None
        }
    ]
}

def run_tests(test_mode="all"):
    """
    Run test suite for all 6 query types.
    
    Args:
        test_mode: "all", "quick" (1 per type), or specific type
    """
    print("=" * 70)
    print("[TEST SUITE] COMPREHENSIVE QUERY TYPE TEST SUITE")
    print("=" * 70)
    print(f"\nMode: {test_mode}")
    print(f"Query Types: 6 (NORMAL, COMPREHENSIVE, LONG, COGNITIVE, COMPARATIVE, COMPLEX)")
    
    # Load system
    print("\n[INIT] Loading grounded LLM system...")
    llm = GroundedLLM(
        rag_index_path=Path("artifacts/rag_index"),
        knowledge_graph_path=Path("artifacts/knowledge_base/knowledge_graph.graphml"),
        rules_path=Path("artifacts/knowledge_base/extracted_rules.json"),
        variants_db_path=Path("artifacts/knowledge_base/variants_database.json")
    )
    
    # Select tests based on mode
    if test_mode == "quick":
        # Run 1 test per type (6 total)
        test_selection = {qtype: cases[:1] for qtype, cases in TEST_CASES.items()}
    elif test_mode == "all":
        # Run all 30 tests
        test_selection = TEST_CASES
    elif test_mode in TEST_CASES:
        # Run all tests for specific type
        test_selection = {test_mode: TEST_CASES[test_mode]}
    else:
        print(f"❌ Unknown test mode: {test_mode}")
        return
    
    # Run tests
    results = {
        "total_tests": 0,
        "passed": 0,
        "failed": 0,
        "abstained": 0,
        "hallucinations": 0,
        "total_time": 0,
        "by_type": {}
    }
    
    for query_type, test_cases in test_selection.items():
        print(f"\n{'=' * 70}")
        print(f"[TYPE] TESTING: {query_type.upper()} (Goal: {len(test_cases)} tests)")
        print("=" * 70)
        
        type_results = {
            "tests": 0,
            "passed": 0,
            "failed": 0,
            "abstained": 0,
            "avg_time": 0,
            "times": []
        }
        
        for test_case in test_cases:
            results["total_tests"] += 1
            type_results["tests"] += 1
            
            print(f"\n[TEST] {test_case['id']}")
            print(f"Query: {test_case['query']}")
            print(f"Gene: {test_case['gene']}")
            print(f"Variation: {test_case['variation']}")
            
            start_time = time.time()
            
            try:
                result = llm.query(
                    question=test_case['query'],
                    query_type=query_type,
                    gene=test_case['gene'],
                    variation=test_case['variation']
                )
                
                elapsed = time.time() - start_time
                results["total_time"] += elapsed
                type_results["times"].append(elapsed)
                
                print(f"\n[TIME] Response Time: {elapsed:.2f}s")
                print(f"[RESULTS]")
                print(f"  - Abstained: {result.abstained}")
                print(f"  - Confidence: {result.confidence}")
                print(f"  - Evidence Chunks: {len(result.evidence_chunks)}")
                print(f"  - KG Facts: {len(result.knowledge_graph_facts)}")
                
                print(f"\n[ANSWER] ({len(result.answer)} chars):")
                print(result.answer[:500])
                if len(result.answer) > 500:
                    print(f"... (truncated, total {len(result.answer)} chars)")
                
                # Check for hallucinations (basic check)
                has_hallucination = False
                if "NOTREAL" in result.answer or "FAKE" in result.answer:
                    has_hallucination = True
                    results["hallucinations"] += 1
                
                if result.abstained:
                    results["abstained"] += 1
                    type_results["abstained"] += 1
                    print(f"\n[WARN] Status: ABSTAINED ({result.abstain_reason})")
                elif has_hallucination:
                    results["failed"] += 1
                    type_results["failed"] += 1
                    print(f"\n[FAIL] Status: FAILED (Hallucination detected)")
                else:
                    results["passed"] += 1
                    type_results["passed"] += 1
                    print(f"\n[PASS] Status: PASSED")
                
            except Exception as e:
                elapsed = time.time() - start_time
                results["failed"] += 1
                type_results["failed"] += 1
                print(f"\n[ERROR] Status: ERROR - {str(e)}")
        
        # Calculate type statistics
        type_results["avg_time"] = sum(type_results["times"]) / len(type_results["times"]) if type_results["times"] else 0
        results["by_type"][query_type] = type_results
        
        print(f"\n[SUMMARY] {query_type.upper()}:")
        print(f"  - Total: {type_results['tests']}")
        print(f"  - Passed: {type_results['passed']} ({type_results['passed']/type_results['tests']*100:.1f}%)")
        print(f"  - Failed: {type_results['failed']}")
        print(f"  - Abstained: {type_results['abstained']}")
        print(f"  - Avg Time: {type_results['avg_time']:.2f}s")
    
    # Final summary
    print("\n" + "=" * 70)
    print("[FINAL] TEST SUMMARY")
    print("=" * 70)
    print(f"\nTotal Tests: {results['total_tests']}")
    print(f"[PASS] Passed: {results['passed']} ({results['passed']/results['total_tests']*100:.1f}%)")
    print(f"[FAIL] Failed: {results['failed']}")
    print(f"[WARN] Abstained: {results['abstained']}")
    print(f"[GUARD] Hallucinations: {results['hallucinations']}")
    print(f"[TIME] Total Time: {results['total_time']:.2f}s")
    print(f"[TIME] Avg Time per Test: {results['total_time']/results['total_tests']:.2f}s")
    
    print(f"\n[BY TYPE]")
    for qtype, stats in results["by_type"].items():
        print(f"  {qtype.upper()}: {stats['passed']}/{stats['tests']} passed, avg {stats['avg_time']:.2f}s")
    
    # Success criteria
    pass_rate = results['passed'] / results['total_tests'] * 100
    hallucination_rate = results['hallucinations'] / results['total_tests'] * 100
    
    print(f"\n[CRITERIA] SUCCESS CRITERIA:")
    print(f"  - Pass Rate: {pass_rate:.1f}% (Target: > 95%)")
    print(f"  - Hallucination Rate: {hallucination_rate:.1f}% (Target: 0%)")
    
    if pass_rate >= 95 and hallucination_rate == 0:
        print(f"\n[SUCCESS] ALL TESTS PASSED! System ready for production.")
    elif hallucination_rate == 0:
        print(f"\n[OK] No hallucinations detected! Some abstentions expected.")
    else:
        print(f"\n[WARN] System needs improvement (hallucinations detected or low pass rate).")
    
    return results

if __name__ == "__main__":
    import sys
    
    # Parse command line arguments
    mode = "quick"  # Default to quick mode (6 tests)
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    
    print(f"\n[START] Starting test suite in '{mode}' mode...")
    print(f"   - 'quick': 1 test per type (6 total)")
    print(f"   - 'all': All 30 tests")
    print(f"   - 'normal', 'comprehensive', etc.: All tests for that type\n")
    
    results = run_tests(mode)
    
    # Exit code based on results
    if results["hallucinations"] == 0 and results["passed"] / results["total_tests"] >= 0.95:
        sys.exit(0)  # Success
    else:
        sys.exit(1)  # Failure
