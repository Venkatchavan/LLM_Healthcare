"""
Enhanced LLM Explainer with Detailed Prompts
Uses longer, more comprehensive prompts (~1000 tokens) for higher accuracy
and longer responses (1000-1500 tokens) for complex medical queries.
"""

import logging
import requests
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class EnhancedExplanationResult:
    """Result from enhanced LLM explanation generation."""
    explanation: str
    confidence: str  # "high", "medium", "low"
    abstained: bool
    reasoning: Optional[str] = None
    model_used: Optional[str] = None
    clinical_implications: Optional[str] = None
    treatment_options: Optional[str] = None
    prognosis_info: Optional[str] = None


class EnhancedLLMExplainer:
    """
    Enhanced LLM Explainer with detailed prompts and longer responses.
    
    Improvements over basic LLMExplainer:
    - Longer prompts (~1000 tokens) with examples and guidelines
    - Extended responses (1000-1500 tokens)
    - Structured output (clinical implications, treatment, prognosis)
    - Higher accuracy for complex medical reasoning
    """
    
    def __init__(
        self,
        model_name: str = "phi3:3.8b",
        ollama_url: str = "http://localhost:11434",
        temperature: float = 0.3,
        max_tokens: int = 1500  # Increased from 500
    ):
        """
        Initialize enhanced LLM explainer.
        
        Args:
            model_name: Ollama model to use
            ollama_url: Ollama API endpoint
            temperature: Generation temperature (0.0-1.0)
            max_tokens: Max tokens to generate (1000-1500 recommended)
        """
        self.model_name = model_name
        self.ollama_url = ollama_url
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        logger.info(f"Initialized Enhanced LLM Explainer: {model_name}, max_tokens={max_tokens}")
        self._check_ollama_available()
    
    def _check_ollama_available(self) -> bool:
        """Check if Ollama service is running."""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m['name'] for m in models]
                
                if self.model_name not in model_names:
                    logger.warning(f"Model {self.model_name} not found. Run: ollama pull {self.model_name}")
                    return False
                
                logger.info(f"Ollama service available with {len(models)} models")
                return True
            return False
        except requests.exceptions.RequestException as e:
            logger.error(f"Cannot connect to Ollama: {e}")
            return False
    
    def generate_detailed_explanation(
        self,
        query: str,
        evidence_chunks: List[Dict],
        gene: Optional[str] = None,
        variation: Optional[str] = None,
        predicted_class: Optional[int] = None,
        confidence: Optional[float] = None
    ) -> EnhancedExplanationResult:
        """
        Generate comprehensive explanation with detailed prompt.
        
        Args:
            query: User's question
            evidence_chunks: Retrieved evidence with 'text', 'similarity', 'source_id'
            gene: Gene name
            variation: Variation name
            predicted_class: Predicted class from classifier
            confidence: Classifier confidence
            
        Returns:
            EnhancedExplanationResult with detailed explanation
        """
        # Check if we should abstain
        if not evidence_chunks:
            return EnhancedExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning="No relevant evidence found"
            )
        
        max_similarity = max(chunk['similarity'] for chunk in evidence_chunks)
        if max_similarity < 0.3:
            return EnhancedExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning=f"Low evidence similarity ({max_similarity:.2f} < 0.3)"
            )
        
        # Build enhanced prompt
        prompt = self._build_enhanced_prompt(
            query, evidence_chunks, gene, variation, predicted_class, confidence
        )
        
        # Generate with LLM
        try:
            response_text = self._call_ollama(prompt)
            
            # Parse structured response
            result = self._parse_structured_response(response_text, evidence_chunks)
            return result
        
        except Exception as e:
            logger.error(f"Enhanced LLM generation failed: {e}")
            return EnhancedExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning=f"Generation error: {str(e)}"
            )
    
    def _build_enhanced_prompt(
        self,
        query: str,
        evidence_chunks: List[Dict],
        gene: Optional[str],
        variation: Optional[str],
        predicted_class: Optional[int],
        confidence: Optional[float]
    ) -> str:
        """
        Build comprehensive prompt with detailed guidelines and examples.
        Target: ~1000 tokens for maximum accuracy.
        """
        prompt = f"""You are an expert medical AI assistant specializing in cancer genomics and precision oncology. Your role is to provide evidence-based, comprehensive explanations about genetic variants and their clinical significance.

**CRITICAL GUIDELINES:**
1. Base ALL statements on provided evidence - DO NOT hallucinate or invent information
2. Use proper medical terminology while remaining accessible
3. Express uncertainty clearly when evidence is limited
4. Include specific citations [Evidence N] for all claims
5. Structure response into clear sections
6. Provide actionable clinical insights when possible
7. Acknowledge limitations and gaps in current knowledge

**VARIANT CLASSIFICATION SYSTEM (Reference):**
- Class 0: Likely Benign
- Class 1: Benign  
- Class 2: Probably Benign
- Class 3: Likely Pathogenic
- Class 4: Pathogenic
- Class 5: Probably Pathogenic
- Class 6: Uncertain Significance (VUS)
- Class 7: Drug Response/Pharmacogenomics
- Class 8: Other/Research-only

**CURRENT CASE:**
"""
        
        if gene:
            prompt += f"\n**Gene:** {gene}"
        if variation:
            prompt += f"\n**Variation:** {variation}"
        if predicted_class is not None:
            class_names = ["Likely Benign", "Benign", "Probably Benign", "Likely Pathogenic", 
                          "Pathogenic", "Probably Pathogenic", "VUS", "Drug Response", "Other"]
            prompt += f"\n**AI Prediction:** Class {predicted_class} ({class_names[predicted_class]})"
        if confidence is not None:
            prompt += f"\n**Prediction Confidence:** {confidence:.1%}"
        
        prompt += f"\n\n**Clinical Question:** {query}\n"
        
        prompt += "\n**EVIDENCE FROM MEDICAL LITERATURE:**\n"
        prompt += "(Evidence quality indicators: Similarity score represents relevance to query)\n\n"
        
        # Add evidence chunks with rich context
        for i, chunk in enumerate(evidence_chunks[:5], 1):  # Use top 5
            similarity = chunk.get('similarity', 0)
            text = chunk.get('text', '')[:800]  # Longer excerpts
            source_id = chunk.get('source_id', 'Unknown')
            
            quality = "HIGH" if similarity >= 0.7 else "MEDIUM" if similarity >= 0.5 else "LOW"
            
            prompt += f"\n[Evidence {i}] | Quality: {quality} | Similarity: {similarity:.3f} | Source: {source_id}\n"
            prompt += f"{text}\n"
            if i < len(evidence_chunks[:5]):
                prompt += "\n---\n"
        
        prompt += """

**RESPONSE STRUCTURE REQUIRED:**

Please provide a comprehensive analysis structured as follows:

**1. CLINICAL SIGNIFICANCE:**
- What is the overall clinical impact of this variant?
- How does it affect normal gene function?
- What is the mechanism of pathogenicity (if applicable)?
- Cite specific evidence: [Evidence N]

**2. CLINICAL IMPLICATIONS:**
- How should clinicians interpret this variant?
- What actions might be recommended?
- Are there specific populations affected differently?
- Cite supporting evidence: [Evidence N]

**3. TREATMENT CONSIDERATIONS:**
- Are there targeted therapies available or under investigation?
- How might this affect standard treatment approaches?
- What about drug response or resistance patterns?
- Cite relevant evidence: [Evidence N]

**4. PROGNOSIS:**
- What is known about outcomes for patients with this variant?
- Are there prognostic markers or risk stratifications?
- How does this compare to wild-type?
- Cite evidence: [Evidence N]

**5. EVIDENCE QUALITY & LIMITATIONS:**
- What is the strength of the evidence base?
- What are the gaps in current knowledge?
- Are there conflicting findings?
- What level of confidence do you have in this assessment?

**EXAMPLE OF GOOD RESPONSE FORMAT:**

**1. CLINICAL SIGNIFICANCE:**
The TP53 R175H mutation is a well-characterized hotspot variant that significantly impairs the tumor suppressor function of p53 [Evidence 1]. This mutation occurs in the DNA-binding domain and disrupts the protein's ability to bind target genes, effectively preventing its role in cell cycle regulation and apoptosis [Evidence 2]. Studies indicate this is a gain-of-function mutation that not only loses wild-type activity but also promotes oncogenic phenotypes [Evidence 3].

[Continue with other sections...]

**IMPORTANT REMINDERS:**
- Keep each section 2-4 sentences
- Always cite evidence using [Evidence N] format
- Express uncertainty when appropriate ("may", "suggests", "limited evidence indicates")
- Do not speculate beyond provided evidence
- If evidence doesn't address a section, state "Evidence does not provide information on [topic]"
- Total response should be 600-1200 words for comprehensive coverage

**YOUR RESPONSE:**"""
        
        return prompt
    
    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API to generate response."""
        url = f"{self.ollama_url}/api/generate"
        
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "top_p": 0.9,
                "top_k": 40,
                "repeat_penalty": 1.1
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=120)  # Increased timeout
            response.raise_for_status()
            
            result = response.json()
            generated_text = result.get('response', '').strip()
            
            logger.info(f"Generated {len(generated_text)} characters in enhanced mode")
            return generated_text
        
        except requests.exceptions.Timeout:
            logger.error("LLM generation timed out (120s)")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API error: {e}")
            raise
    
    def _parse_structured_response(
        self, response_text: str, evidence_chunks: List[Dict]
    ) -> EnhancedExplanationResult:
        """Parse structured response into components."""
        
        # Extract sections if present
        sections = {
            "clinical_significance": "",
            "clinical_implications": "",
            "treatment": "",
            "prognosis": ""
        }
        
        # Simple section extraction (can be enhanced with regex)
        if "CLINICAL SIGNIFICANCE:" in response_text.upper():
            sections["clinical_significance"] = self._extract_section(
                response_text, "CLINICAL SIGNIFICANCE", "CLINICAL IMPLICATIONS"
            )
        
        if "CLINICAL IMPLICATIONS:" in response_text.upper():
            sections["clinical_implications"] = self._extract_section(
                response_text, "CLINICAL IMPLICATIONS", "TREATMENT"
            )
        
        if "TREATMENT" in response_text.upper():
            sections["treatment"] = self._extract_section(
                response_text, "TREATMENT", "PROGNOSIS"
            )
        
        if "PROGNOSIS:" in response_text.upper():
            sections["prognosis"] = self._extract_section(
                response_text, "PROGNOSIS", "EVIDENCE QUALITY"
            )
        
        # Assess confidence
        confidence = self._assess_confidence(evidence_chunks, response_text)
        
        return EnhancedExplanationResult(
            explanation=response_text,
            confidence=confidence,
            abstained=False,
            model_used=self.model_name,
            clinical_implications=sections["clinical_implications"] or None,
            treatment_options=sections["treatment"] or None,
            prognosis_info=sections["prognosis"] or None
        )
    
    def _extract_section(self, text: str, start_marker: str, end_marker: str) -> str:
        """Extract text between two section markers."""
        try:
            start_idx = text.upper().find(start_marker)
            if start_idx == -1:
                return ""
            
            end_idx = text.upper().find(end_marker, start_idx + len(start_marker))
            if end_idx == -1:
                # Take until end of text
                section = text[start_idx + len(start_marker):].strip()
            else:
                section = text[start_idx + len(start_marker):end_idx].strip()
            
            # Remove section number and colon
            section = section.lstrip("0123456789. :")
            return section.strip()
        except Exception as e:
            logger.warning(f"Section extraction failed: {e}")
            return ""
    
    def _assess_confidence(
        self, evidence_chunks: List[Dict], explanation: str
    ) -> str:
        """Assess confidence level."""
        max_sim = max(chunk['similarity'] for chunk in evidence_chunks)
        avg_sim = sum(chunk['similarity'] for chunk in evidence_chunks) / len(evidence_chunks)
        
        uncertainty_markers = [
            "may", "might", "possibly", "unclear", "insufficient",
            "limited evidence", "uncertain", "suggests", "indicates",
            "not well characterized", "requires further"
        ]
        
        uncertainty_count = sum(
            1 for marker in uncertainty_markers if marker in explanation.lower()
        )
        
        if max_sim >= 0.75 and avg_sim >= 0.65 and uncertainty_count <= 3:
            return "high"
        elif max_sim >= 0.55 and avg_sim >= 0.45 and uncertainty_count <= 6:
            return "medium"
        else:
            return "low"


def main():
    """Test enhanced LLM explainer."""
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("\n" + "="*70)
    print("Enhanced LLM Explainer Test (Detailed Prompts + Long Responses)")
    print("="*70)
    
    # Initialize
    explainer = EnhancedLLMExplainer(
        model_name="phi3:3.8b",
        temperature=0.3,
        max_tokens=1500
    )
    
    # Complex test query
    test_query = "What are the comprehensive clinical implications of this TP53 mutation, including treatment considerations and prognosis?"
    
    test_evidence = [
        {
            "text": "TP53 mutations are among the most frequent genetic alterations in human cancer, occurring in over 50% of malignancies. The R175H variant is a hotspot mutation located in the DNA-binding domain. This mutation not only loses wild-type p53 function but also gains oncogenic properties, promoting tumor growth and metastasis. Studies show R175H mutants exhibit dominant-negative effects over remaining wild-type alleles.",
            "similarity": 0.85,
            "source_id": 123
        },
        {
            "text": "Patients harboring TP53 R175H mutations demonstrate significantly reduced response to conventional chemotherapy agents including cisplatin and doxorubicin. However, emerging evidence suggests that MDM2 inhibitors such as nutlin-3a may restore p53 pathway activity in some contexts. Clinical trials are investigating combination approaches with checkpoint inhibitors.",
            "similarity": 0.78,
            "source_id": 456
        },
        {
            "text": "Prognostic analysis of TP53 R175H across multiple cancer types reveals consistently poor outcomes, with median overall survival reduced by 30-40% compared to TP53 wild-type tumors. The mutation is associated with increased metastatic potential, therapy resistance, and higher rates of disease recurrence. Risk stratification models incorporate TP53 status as a major prognostic factor.",
            "similarity": 0.73,
            "source_id": 789
        }
    ]
    
    print("\n📋 Test Case: Complex TP53 R175H Analysis")
    print(f"Query: {test_query}")
    print(f"Evidence chunks: {len(test_evidence)}")
    print(f"Max tokens: {explainer.max_tokens}")
    print("\n⏳ Generating detailed response (this may take 15-30 seconds)...\n")
    
    result = explainer.generate_detailed_explanation(
        query=test_query,
        evidence_chunks=test_evidence,
        gene="TP53",
        variation="R175H",
        predicted_class=4,
        confidence=0.92
    )
    
    print("="*70)
    print("✅ ENHANCED EXPLANATION GENERATED")
    print("="*70)
    print(f"\n📊 Metadata:")
    print(f"  Confidence: {result.confidence}")
    print(f"  Model: {result.model_used}")
    print(f"  Length: {len(result.explanation)} characters")
    print(f"  Abstained: {result.abstained}")
    
    print(f"\n📝 Full Explanation:\n")
    print(result.explanation)
    
    if result.clinical_implications:
        print(f"\n🏥 Extracted Clinical Implications:")
        print(result.clinical_implications[:200] + "...")
    
    if result.treatment_options:
        print(f"\n💊 Extracted Treatment Info:")
        print(result.treatment_options[:200] + "...")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    main()
