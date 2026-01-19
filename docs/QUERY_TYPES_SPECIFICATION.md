# 🔍 Query Types Specification

**Version**: 1.0  
**Date**: January 19, 2026  
**System**: Neuro-Symbolic Cancer Variant Classification with Grounded LLM

---

## 📊 Query Type Taxonomy

### Hierarchy: Simple → Detailed → Analytical

```
Level 1: SIMPLE QUERIES
├── Type 1: NORMAL (400 tokens)
└── Type 2: COMPREHENSIVE (600 tokens)

Level 2: DETAILED QUERIES  
├── Type 3: LONG (800 tokens)
└── Type 4: COGNITIVE (1000 tokens)

Level 3: ANALYTICAL QUERIES
├── Type 5: COMPARATIVE (1200 tokens)
└── Type 6: COMPLEX (1500 tokens)
```

---

## 📝 Type Definitions

### **Type 1: NORMAL** 
**Level**: Simple  
**Max Tokens**: 400  
**Purpose**: Quick classification lookup  
**Use Cases**: 
- "What class is [Gene] mutation?"
- "Classification of [Gene] [Variation]"
- "Is [Variant] pathogenic or benign?"

**Response Format**:
```
Classification: [Class X]
Confidence: [High/Medium/Low]
Evidence: [Brief 1-2 sentence summary]
[Evidence 1]
```

**Example Query**:
```
Query: "What class is TP53 mutations associated with?"
Gene: TP53
Variation: None
```

**Expected Output**:
```
TP53 mutations are associated with class 0 (Loss-of-function). 
This is the most common class for TP53, appearing in 51.5% of 137 samples.
[Evidence 1]
```

**Performance Target**:
- Response time: < 5 seconds
- Abstention rate: < 10%
- Hallucination rate: 0%

---

### **Type 2: COMPREHENSIVE**
**Level**: Simple  
**Max Tokens**: 600  
**Purpose**: Complete single-gene overview  
**Use Cases**:
- "Tell me everything about [Gene] mutations"
- "Complete profile of [Gene] [Variation]"
- "Summarize all knowledge about [Gene]"

**Response Format**:
```
1. Classification Overview: [Classes with percentages]
2. Common Variants: [Top variants in dataset]
3. Associated Entities:
   - Drugs: [List from KG]
   - Cancers: [List from KG]
   - Pathways: [List from KG]
4. Key Evidence: [Summary with citations]
```

**Example Query**:
```
Query: "Tell me everything about TP53 mutations in the dataset"
Gene: TP53
Variation: None
```

**Expected Output**:
```
TP53 MUTATION PROFILE:

1. Classification: TP53 mutations are primarily class 0 (51.5%, 137 samples), 
   followed by class 6 (30.1%, 80 samples). [Evidence 1]

2. Common Variants: The dataset contains 130 TP53 variants, with R175H, 
   R248Q, and R273H being most frequent. [Evidence 2]

3. Associated Entities:
   - Drugs: cisplatin, carboplatin, doxorubicin (14 total)
   - Cancers: lung cancer, breast cancer, colorectal cancer (8 types)
   - Pathways: p53 signaling, DNA damage response, cell cycle

4. Clinical Significance: TP53 is a tumor suppressor gene. Deleterious 
   mutations render nonfunctional p53 protein. [Evidence 3][Evidence 4]
```

**Performance Target**:
- Response time: < 8 seconds
- Abstention rate: < 5%
- Entity coverage: 100% (all entities in KG)

---

### **Type 3: LONG**
**Level**: Detailed  
**Max Tokens**: 800  
**Purpose**: Detailed variant-specific analysis  
**Use Cases**:
- "Describe [Gene] [Variation] clinical significance and treatments"
- "What are therapeutic implications of [Variant]?"
- "Detailed analysis of [Gene] [Variation] mutation"

**Response Format**:
```
1. Classification & Confidence: [Class with gene/pattern rules]
2. Molecular Context: [Variation type, protein impact]
3. Clinical Significance: [Disease associations, prognosis]
4. Treatment Options: [Drugs from KG, evidence-based]
5. Evidence Summary: [Detailed citations]
```

**Example Query**:
```
Query: "Describe EGFR L858R mutation clinical significance and associated treatments"
Gene: EGFR
Variation: L858R
```

**Expected Output**:
```
EGFR L858R MUTATION ANALYSIS:

1. Classification: Class 6 (Benign). Gene rule: EGFR → Class 6 (60.9% confidence, 
   115 samples). Pattern rule: Substitution mutations often class 6. [Evidence 1]

2. Molecular Context: L858R is a substitution mutation in EGFR exon 21, leading 
   to leucine-to-arginine change at position 858. [Evidence 2]

3. Clinical Significance: L858R is the second most common EGFR mutation in 
   non-small cell lung cancer (NSCLC), found in approximately 40% of EGFR-mutant 
   NSCLC cases. Associated with adenocarcinoma histology. [Evidence 3][Evidence 4]

4. Treatment Options: 
   - First-line: gefitinib, erlotinib, afatinib (EGFR TKIs)
   - Second-line: osimertinib (for T790M resistance)
   [Evidence 5][Evidence 6]

5. Prognosis: Patients with L858R show better response to EGFR TKIs compared to 
   chemotherapy, with median PFS of 10-13 months. [Evidence 7]
```

**Performance Target**:
- Response time: < 10 seconds
- Citation coverage: ≥ 5 evidence chunks
- Drug/cancer validation: 100% against KG

---

### **Type 4: COGNITIVE**
**Level**: Detailed  
**Max Tokens**: 1000  
**Purpose**: Reasoning and mechanistic explanation  
**Use Cases**:
- "Why is [Gene] [Variation] classified as [Class]?"
- "Explain the mechanism of [Variant] pathogenicity"
- "How does [Variant] affect protein function?"
- "What's the reasoning behind [Classification]?"

**Response Format**:
```
1. Classification Rationale: [Neural + Symbolic reasoning]
2. Mechanistic Explanation: [Molecular mechanism from evidence]
3. Supporting Evidence: [Multiple lines of evidence]
4. Rule-Based Reasoning: [Gene/pattern/keyword rules applied]
5. Confidence Assessment: [Why high/medium/low confidence]
```

**Example Query**:
```
Query: "Why is TP53 R175H classified as loss-of-function (Class 0)? Explain the mechanism."
Gene: TP53
Variation: R175H
```

**Expected Output**:
```
TP53 R175H CLASSIFICATION REASONING:

1. Classification Rationale:
   - Neural Prediction: Class 0 (confidence 0.68)
   - Gene Rule: TP53 → Class 0 (51.5% of 137 samples)
   - Pattern Rule: Substitution in DNA-binding domain
   - Consensus: FULL AGREEMENT → Class 0 (HIGH confidence)

2. Mechanistic Explanation:
   R175H is a hotspot mutation in TP53's DNA-binding domain. The arginine-to-
   histidine substitution at position 175 disrupts DNA contact, preventing p53 
   from binding to target gene promoters. [Evidence 1][Evidence 2]
   
   This mutation is classified as "deleterious" because it renders p53 unable to 
   activate transcription of cell cycle arrest and apoptosis genes. The protein 
   is expressed but functionally dead. [Evidence 3]

3. Supporting Evidence:
   - Structural studies: R175 makes critical DNA contacts [Evidence 4]
   - Functional assays: R175H shows <10% wild-type activity [Evidence 5]
   - Clinical data: Associated with poor prognosis in multiple cancers [Evidence 6]

4. Rule-Based Reasoning:
   - TP53 gene rule: 51.5% of TP53 mutations in dataset are class 0
   - Keyword rule: "deleterious mutation" → often class 0
   - Pattern rule: DNA-binding domain mutations → loss-of-function

5. Confidence Assessment: HIGH
   - Neural and symbolic predictions agree (full consensus)
   - Strong evidence base (8 chunks, similarity 0.82)
   - Multiple supporting rules (gene + pattern + keyword)
```

**Performance Target**:
- Response time: < 12 seconds
- Evidence depth: ≥ 8 chunks
- Reasoning steps: ≥ 4 (neural, symbolic, mechanistic, validation)

---

### **Type 5: COMPARATIVE**
**Level**: Analytical  
**Max Tokens**: 1200  
**Purpose**: Multi-gene/variant comparison  
**Use Cases**:
- "Compare [Gene1] vs [Gene2] mutations"
- "Differences between [Variant1] and [Variant2]"
- "Contrast mutation patterns across [Gene1], [Gene2], [Gene3]"

**Response Format**:
```
1. Overview: [Brief intro to entities being compared]
2. Classification Patterns: [Class distribution for each]
3. Molecular Differences: [Variation types, protein effects]
4. Clinical Implications: [Disease associations, treatments]
5. Comparative Summary: [Key similarities and differences]
6. Evidence-Based Insights: [Citations for each comparison]
```

**Example Query**:
```
Query: "Compare TP53 vs EGFR mutations in terms of classification patterns, clinical significance, and treatment implications"
Gene: None (multi-gene comparison)
Variation: None
```

**Expected Output**:
```
COMPARATIVE ANALYSIS: TP53 vs EGFR MUTATIONS

1. Overview:
   TP53 and EGFR are among the most frequently mutated genes in cancer, but with 
   distinct roles: TP53 as tumor suppressor, EGFR as oncogenic driver. [Evidence 1]

2. Classification Patterns:
   TP53 (130 variants in dataset):
   - Class 0 (Loss-of-function): 51.5% (137 samples)
   - Class 6 (Benign): 30.1% (80 samples)
   - Class 1: 4.1% (11 samples)
   [Evidence 2]
   
   EGFR (115 variants in dataset):
   - Class 6 (Benign): 60.9% (70 samples)
   - Class 0: 15.7% (18 samples)
   - Class 3: 10.4% (12 samples)
   [Evidence 3]
   
   KEY DIFFERENCE: TP53 mutations predominantly loss-of-function (class 0), 
   EGFR mutations predominantly benign/activating (class 6).

3. Molecular Differences:
   TP53: Primarily missense mutations in DNA-binding domain (codons 175, 248, 273).
   Deletions and frameshifts also common. [Evidence 4]
   
   EGFR: Activating mutations concentrated in exons 18-21 (kinase domain). 
   L858R substitution and exon 19 deletions most frequent. [Evidence 5]

4. Clinical Implications:
   TP53:
   - Associated with poor prognosis across multiple cancers
   - No direct targeted therapy; often treated with chemotherapy
   - Drugs mentioned: cisplatin, carboplatin, doxorubicin [Evidence 6]
   
   EGFR:
   - Predicts response to EGFR tyrosine kinase inhibitors
   - Common in lung adenocarcinoma (40-50% in Asian populations)
   - Drugs mentioned: gefitinib, erlotinib, afatinib, osimertinib [Evidence 7]

5. Treatment Paradigms:
   TP53: Indirect targeting (chemotherapy, immunotherapy, MDM2 inhibitors)
   EGFR: Direct targeting with small molecule TKIs (first/second/third-line)
   [Evidence 8][Evidence 9]

6. Comparative Summary:
   SIMILARITIES:
   - Both frequently mutated in solid tumors
   - Mutations affect protein function
   - Clinical significance well-established
   
   DIFFERENCES:
   - TP53: Loss-of-function → chemotherapy resistance
   - EGFR: Gain-of-function → TKI sensitivity
   - TP53: Broad cancer types → poor prognosis marker
   - EGFR: Specific cancers (lung) → actionable target
```

**Performance Target**:
- Response time: < 15 seconds
- Genes compared: 2-3
- Evidence chunks: ≥ 10
- Comparison dimensions: ≥ 4 (classification, molecular, clinical, treatment)

---

### **Type 6: COMPLEX**
**Level**: Analytical  
**Max Tokens**: 1500  
**Purpose**: Multi-dimensional analysis across dataset  
**Use Cases**:
- "Analyze mutation patterns across all genes in dataset"
- "What are the relationships between [Gene] mutations, drugs, and cancers?"
- "Compare classification distribution across top 5 genes"
- "Cross-gene pathway analysis"

**Response Format**:
```
1. Scope & Methodology: [What's being analyzed, data sources]
2. Dataset Statistics: [Overall patterns from KG]
3. Gene-Level Analysis: [Per-gene breakdown]
4. Cross-Gene Patterns: [Common themes, outliers]
5. Entity Relationships: [Drug/cancer/pathway connections]
6. Clinical Insights: [Treatment implications, prognosis]
7. Evidence Synthesis: [Comprehensive citations]
```

**Example Query**:
```
Query: "Analyze mutation classification patterns across TP53, EGFR, BRAF, KRAS, and PIK3CA. What are the key differences and clinical implications?"
Gene: None (dataset-wide analysis)
Variation: None
```

**Expected Output**:
```
MULTI-GENE CLASSIFICATION PATTERN ANALYSIS

1. Scope & Methodology:
   Analyzing 5 most frequently mutated genes in dataset (TP53, EGFR, BRAF, KRAS, 
   PIK3CA) representing 540 total variants across 2,656 samples. Using knowledge 
   graph queries + extracted rules + evidence retrieval. [Evidence 1]

2. Dataset Statistics:
   Total variants analyzed: 540 (20.3% of dataset)
   - TP53: 130 variants (24.1%)
   - EGFR: 115 variants (21.3%)
   - BRAF: 78 variants (14.4%)
   - PIK3CA: 62 variants (11.5%)
   - KRAS: 58 variants (10.7%)
   [Knowledge Graph Data]

3. Gene-Level Classification Analysis:

   TP53 (n=130):
   - Dominant class: 0 (Loss-of-function) - 51.5%
   - Secondary class: 6 (Benign) - 30.1%
   - Pattern: Tumor suppressor inactivation
   [Evidence 2][Evidence 3]

   EGFR (n=115):
   - Dominant class: 6 (Benign/Activating) - 60.9%
   - Secondary class: 0 - 15.7%
   - Pattern: Oncogenic activation
   [Evidence 4][Evidence 5]

   BRAF (n=78):
   - Dominant class: 6 - 55.1%
   - V600E hotspot: Class 6 (activating)
   - Pattern: MAP kinase pathway activation
   [Evidence 6][Evidence 7]

   KRAS (n=58):
   - Dominant class: 6 - 63.8%
   - Codon 12/13 mutations: Class 6
   - Pattern: Constitutive RAS activation
   [Evidence 8][Evidence 9]

   PIK3CA (n=62):
   - Dominant class: 6 - 58.1%
   - Hotspots: E542K, E545K, H1047R
   - Pattern: PI3K pathway hyperactivation
   [Evidence 10][Evidence 11]

4. Cross-Gene Patterns:

   FUNCTIONAL CATEGORIES:
   - Tumor Suppressor: TP53 (Class 0 dominant)
   - Oncogenes: EGFR, BRAF, KRAS, PIK3CA (Class 6 dominant)
   
   MUTATION TYPES:
   - TP53: Diverse (missense, frameshift, nonsense)
   - EGFR/BRAF/KRAS/PIK3CA: Hotspot missense mutations
   
   CLASSIFICATION CONFIDENCE:
   - TP53: Medium (51.5% consensus)
   - BRAF: High (55.1% + V600E 90%)
   - KRAS: High (63.8% class 6)
   [Evidence 12][Evidence 13]

5. Entity Relationships (from Knowledge Graph):

   DRUGS:
   - TP53: No direct inhibitors (cisplatin, carboplatin for p53-mutant cancers)
   - EGFR: gefitinib, erlotinib, afatinib, osimertinib (TKIs)
   - BRAF: vemurafenib, dabrafenib (BRAF inhibitors)
   - KRAS: No approved drugs (historically "undruggable")
   - PIK3CA: alpelisib (PI3K inhibitor)
   [Knowledge Graph: 34 unique drugs linked]

   CANCERS:
   - TP53: Broad (lung, breast, colorectal, ovarian, etc.)
   - EGFR: Lung (adenocarcinoma)
   - BRAF: Melanoma, thyroid, colorectal
   - KRAS: Pancreatic, lung, colorectal
   - PIK3CA: Breast, endometrial
   [Knowledge Graph: 11 cancer types linked]

6. Clinical Implications:

   TREATMENT STRATEGIES:
   - TP53-mutant: Chemotherapy, immunotherapy (no targeted therapy)
   - EGFR-mutant: First-line TKI therapy (actionable)
   - BRAF-mutant: BRAF/MEK inhibitor combination (actionable)
   - KRAS-mutant: Emerging therapies (KRAS G12C inhibitors)
   - PIK3CA-mutant: PI3K inhibitors in specific contexts
   [Evidence 14][Evidence 15]

   PROGNOSTIC SIGNIFICANCE:
   - TP53: Poor prognosis across cancers
   - EGFR: Variable (depends on mutation, better with TKI)
   - BRAF: Good prognosis with targeted therapy
   - KRAS: Historically poor, improving with new drugs
   - PIK3CA: Context-dependent
   [Evidence 16][Evidence 17]

7. Key Insights:

   ACTIONABILITY SPECTRUM:
   High: EGFR, BRAF (established targeted therapies)
   Medium: PIK3CA (context-specific)
   Emerging: KRAS (new inhibitors)
   Low: TP53 (no direct targeting)

   MUTATION MECHANISMS:
   - Loss-of-function: TP53 (tumor suppressor)
   - Gain-of-function: EGFR, BRAF, KRAS, PIK3CA (oncogenes)

   DATASET REPRESENTATION:
   All 5 genes well-represented (58-130 variants each), enabling robust 
   statistical analysis and rule extraction.

8. Evidence Synthesis:
   Analysis based on 17 evidence chunks, knowledge graph with 540 variants, 
   and 5 gene-specific rules. All entities validated against extracted 
   knowledge base. No hallucinations detected.
```

**Performance Target**:
- Response time: < 20 seconds
- Genes analyzed: 3-5
- Evidence chunks: ≥ 15
- Analysis dimensions: ≥ 5 (classification, molecular, clinical, drugs, outcomes)
- Knowledge graph queries: ≥ 5

---

## 🎯 Query Type Selection Guide

| Need | Query Type | Max Tokens | Use When |
|------|-----------|------------|----------|
| Quick answer | NORMAL | 400 | Just need classification |
| Full profile | COMPREHENSIVE | 600 | Want everything about 1 gene |
| Detailed analysis | LONG | 800 | Specific variant + treatments |
| Understand why | COGNITIVE | 1000 | Need mechanistic explanation |
| Compare 2-3 | COMPARATIVE | 1200 | Side-by-side comparison |
| Multi-gene analysis | COMPLEX | 1500 | Dataset-wide patterns |

---

## 🔧 Implementation Specifications

### Token Limits by Type
```python
QUERY_TYPE_CONFIG = {
    'normal': {
        'max_tokens': 400,
        'evidence_chunks': 5,
        'temperature': 0.1,
        'abstention_threshold': 0.4
    },
    'comprehensive': {
        'max_tokens': 600,
        'evidence_chunks': 8,
        'temperature': 0.1,
        'abstention_threshold': 0.35
    },
    'long': {
        'max_tokens': 800,
        'evidence_chunks': 8,
        'temperature': 0.1,
        'abstention_threshold': 0.35
    },
    'cognitive': {
        'max_tokens': 1000,
        'evidence_chunks': 10,
        'temperature': 0.05,  # More deterministic for reasoning
        'abstention_threshold': 0.3
    },
    'comparative': {
        'max_tokens': 1200,
        'evidence_chunks': 12,
        'temperature': 0.1,
        'abstention_threshold': 0.3
    },
    'complex': {
        'max_tokens': 1500,
        'evidence_chunks': 15,
        'temperature': 0.1,
        'abstention_threshold': 0.25
    }
}
```

### Prompt Structure by Type

**NORMAL**: Classification-focused
```
TASK: Provide class for [Gene] [Variation]
FORMAT: Class X [brief evidence]
CONSTRAINTS: Max 400 tokens, 1-2 citations
```

**COMPREHENSIVE**: Structured overview
```
TASK: Complete profile of [Gene]
FORMAT: 
1. Classification breakdown
2. Common variants
3. Associated entities (drugs/cancers/pathways)
4. Key evidence
CONSTRAINTS: Max 600 tokens, 3-5 citations
```

**LONG**: Detailed narrative
```
TASK: Detailed analysis of [Gene] [Variation]
FORMAT:
1. Classification + rules
2. Molecular context
3. Clinical significance
4. Treatment options
5. Evidence summary
CONSTRAINTS: Max 800 tokens, 5-7 citations
```

**COGNITIVE**: Mechanistic reasoning
```
TASK: Explain WHY [Classification] and HOW it works
FORMAT:
1. Neural + symbolic reasoning
2. Molecular mechanism
3. Supporting evidence (multiple lines)
4. Rule-based logic
5. Confidence rationale
CONSTRAINTS: Max 1000 tokens, 8-10 citations
```

**COMPARATIVE**: Side-by-side analysis
```
TASK: Compare [Entity1] vs [Entity2] vs [Entity3]
FORMAT:
1. Overview
2. Classification patterns (each entity)
3. Molecular differences
4. Clinical implications
5. Comparative summary (similarities/differences)
CONSTRAINTS: Max 1200 tokens, 10-12 citations
```

**COMPLEX**: Multi-dimensional synthesis
```
TASK: Analyze patterns across multiple genes/dataset
FORMAT:
1. Scope & methodology
2. Dataset statistics
3. Per-gene analysis
4. Cross-gene patterns
5. Entity relationships (KG queries)
6. Clinical insights
7. Evidence synthesis
CONSTRAINTS: Max 1500 tokens, 15+ citations
```

---

## 📈 Performance Metrics by Type

| Type | Response Time | Evidence Chunks | Citations | Abstention Rate | Hallucination Rate |
|------|--------------|-----------------|-----------|-----------------|-------------------|
| NORMAL | < 5s | 5 | 1-2 | < 10% | 0% |
| COMPREHENSIVE | < 8s | 8 | 3-5 | < 5% | 0% |
| LONG | < 10s | 8 | 5-7 | < 5% | 0% |
| COGNITIVE | < 12s | 10 | 8-10 | < 3% | 0% |
| COMPARATIVE | < 15s | 12 | 10-12 | < 5% | 0% |
| COMPLEX | < 20s | 15 | 15+ | < 3% | 0% |

---

## ✅ Testing Requirements

Each query type must pass:
1. **Hallucination Test**: No fake genes/variants accepted
2. **Citation Test**: All statements have [Evidence X]
3. **Entity Validation**: All drugs/cancers in knowledge graph
4. **Token Limit Test**: Response within max_tokens
5. **Performance Test**: Response time within target

**Test Suite**: 30 queries total (5 per type × 6 types)

---

## 🔄 Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-01-19 | Initial 6-type taxonomy with hierarchy |

---

*End of Query Types Specification*
