"""
LLM-Enhanced RAG Explanation Generator
Uses local Ollama models to generate natural language explanations
from retrieved evidence chunks.
"""

import logging
import requests
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ExplanationResult:
    """Result from LLM explanation generation."""
    explanation: str
    confidence: str  # "high", "medium", "low"
    abstained: bool
    reasoning: Optional[str] = None
    model_used: Optional[str] = None


class LLMExplainer:
    """
    Generate natural language explanations using local LLM via Ollama.
    
    Supports:
    - Multi-chunk synthesis
    - Citation-aware generation
    - Medical safety checks
    - Abstention policy
    """
    
    def __init__(
        self,
        model_name: str = "phi3:3.8b",
        ollama_url: str = "http://localhost:11434",
        temperature: float = 0.3,
        max_tokens: int = 500
    ):
        """
        Initialize LLM explainer.
        
        Args:
            model_name: Ollama model to use (default: phi3:3.8b)
            ollama_url: Ollama API endpoint
            temperature: Generation temperature (0.0-1.0, lower=more focused)
            max_tokens: Max tokens to generate
        """
        self.model_name = model_name
        self.ollama_url = ollama_url
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        logger.info(f"Initialized LLM Explainer with model: {model_name}")
        
        # Check if Ollama is available
        self._check_ollama_available()
    
    def _check_ollama_available(self) -> bool:
        """Check if Ollama service is running."""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m['name'] for m in models]
                
                if self.model_name not in model_names:
                    logger.warning(
                        f"Model {self.model_name} not found. "
                        f"Available models: {model_names}. "
                        f"Run: ollama pull {self.model_name}"
                    )
                    return False
                
                logger.info(f"Ollama service available with {len(models)} models")
                return True
            else:
                logger.error(f"Ollama API returned status {response.status_code}")
                return False
        except requests.exceptions.RequestException as e:
            logger.error(f"Cannot connect to Ollama: {e}")
            logger.error("Make sure Ollama is running: ollama serve")
            return False
    
    def generate_explanation(
        self,
        query: str,
        evidence_chunks: List[Dict],
        gene: Optional[str] = None,
        variation: Optional[str] = None,
        predicted_class: Optional[int] = None,
        confidence: Optional[float] = None
    ) -> ExplanationResult:
        """
        Generate explanation from retrieved evidence chunks.
        
        Args:
            query: User's question
            evidence_chunks: List of retrieved chunks with 'text', 'similarity', 'source_id'
            gene: Gene name (optional)
            variation: Variation name (optional)
            predicted_class: Predicted class from classifier (optional)
            confidence: Classifier confidence (optional)
            
        Returns:
            ExplanationResult with generated explanation
        """
        # Check if we should abstain
        if not evidence_chunks:
            return ExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning="No relevant evidence found"
            )
        
        # Check similarity threshold
        max_similarity = max(chunk['similarity'] for chunk in evidence_chunks)
        if max_similarity < 0.3:
            return ExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning=f"Low evidence similarity ({max_similarity:.2f} < 0.3)"
            )
        
        # Build prompt
        prompt = self._build_prompt(
            query, evidence_chunks, gene, variation, predicted_class, confidence
        )
        
        # Generate with LLM
        try:
            explanation = self._call_ollama(prompt)
            
            # Determine confidence level
            conf_level = self._assess_confidence(evidence_chunks, explanation)
            
            return ExplanationResult(
                explanation=explanation,
                confidence=conf_level,
                abstained=False,
                model_used=self.model_name
            )
        
        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            return ExplanationResult(
                explanation="",
                confidence="low",
                abstained=True,
                reasoning=f"Generation error: {str(e)}"
            )
    
    def _build_prompt(
        self,
        query: str,
        evidence_chunks: List[Dict],
        gene: Optional[str],
        variation: Optional[str],
        predicted_class: Optional[int],
        confidence: Optional[float]
    ) -> str:
        """Build prompt for LLM."""
        prompt = f"""You are a medical AI assistant specialized in cancer genomics. Generate a clear, evidence-based explanation for the following query.

**Query:** {query}
"""
        
        if gene:
            prompt += f"\n**Gene:** {gene}"
        if variation:
            prompt += f"\n**Variation:** {variation}"
        if predicted_class is not None:
            prompt += f"\n**Predicted Class:** {predicted_class}"
        if confidence is not None:
            prompt += f"\n**Classifier Confidence:** {confidence:.2%}"
        
        prompt += "\n\n**Evidence from medical literature:**\n"
        
        # Add top evidence chunks (limit to top 3 for context window)
        for i, chunk in enumerate(evidence_chunks[:3], 1):
            similarity = chunk.get('similarity', 0)
            text = chunk.get('text', '')[:500]  # Limit chunk length
            source_id = chunk.get('source_id', 'Unknown')
            
            prompt += f"\n[Evidence {i}] (Similarity: {similarity:.2f}, Source: {source_id})\n{text}\n"
        
        prompt += """
\n**Instructions:**
1. Synthesize the evidence into a coherent explanation
2. Address the query directly
3. Cite evidence using [Evidence N] notation
4. If evidence is insufficient, clearly state limitations
5. Use medical terminology but explain complex concepts
6. Keep response concise (2-4 sentences)
7. Do NOT make claims beyond what evidence supports
8. If uncertain, express uncertainty explicitly

**Response:**"""
        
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
                "top_k": 40
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            generated_text = result.get('response', '').strip()
            
            logger.info(f"Generated {len(generated_text)} characters")
            return generated_text
        
        except requests.exceptions.Timeout:
            logger.error("LLM generation timed out (60s)")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API error: {e}")
            raise
    
    def _assess_confidence(
        self, evidence_chunks: List[Dict], explanation: str
    ) -> str:
        """
        Assess confidence level based on evidence quality and explanation.
        
        Returns:
            "high", "medium", or "low"
        """
        # Check evidence similarity
        max_sim = max(chunk['similarity'] for chunk in evidence_chunks)
        avg_sim = sum(chunk['similarity'] for chunk in evidence_chunks) / len(evidence_chunks)
        
        # Check uncertainty markers in explanation
        uncertainty_markers = [
            "may", "might", "possibly", "unclear", "insufficient",
            "limited evidence", "uncertain", "suggests", "indicates"
        ]
        
        has_uncertainty = any(marker in explanation.lower() for marker in uncertainty_markers)
        
        # Determine confidence
        if max_sim >= 0.7 and avg_sim >= 0.6 and not has_uncertainty:
            return "high"
        elif max_sim >= 0.5 and avg_sim >= 0.4:
            return "medium"
        else:
            return "low"
    
    def generate_few_shot_classification(
        self,
        gene: str,
        variation: str,
        text: str,
        examples: Optional[List[Dict]] = None
    ) -> Tuple[int, float]:
        """
        Perform few-shot classification using LLM.
        
        Args:
            gene: Gene name
            variation: Variation name
            text: Clinical text evidence
            examples: Few-shot examples (optional)
            
        Returns:
            (predicted_class, confidence)
        """
        prompt = f"""You are classifying cancer genetic variants into 9 classes based on clinical evidence.

**Gene:** {gene}
**Variation:** {variation}

**Clinical Evidence:**
{text[:2000]}  

**Task:** Predict the class (0-8) that best describes this variant's clinical significance.

**Classes:**
- Class 0: Likely Benign
- Class 1: Benign
- Class 2: Probably Benign
- Class 3: Likely Pathogenic
- Class 4: Pathogenic
- Class 5: Probably Pathogenic
- Class 6: Uncertain Significance
- Class 7: Drug Response
- Class 8: Other

**Instructions:**
1. Analyze the clinical evidence
2. Consider the gene and variation
3. Predict the most likely class (0-8)
4. Provide confidence (0.0-1.0)

**Response format (JSON only):**
{{"class": <0-8>, "confidence": <0.0-1.0>, "reasoning": "<brief explanation>"}}

**Response:**"""
        
        try:
            response_text = self._call_ollama(prompt)
            
            # Parse JSON response
            # Handle potential markdown formatting
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            result = json.loads(response_text.strip())
            
            predicted_class = int(result.get('class', 0))
            confidence = float(result.get('confidence', 0.5))
            
            # Clamp values
            predicted_class = max(0, min(8, predicted_class))
            confidence = max(0.0, min(1.0, confidence))
            
            logger.info(
                f"LLM classification: Class {predicted_class}, "
                f"Confidence {confidence:.2f}"
            )
            
            return predicted_class, confidence
        
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error(f"Failed to parse LLM classification response: {e}")
            logger.error(f"Response was: {response_text[:200]}")
            # Fallback: return middle class with low confidence
            return 4, 0.3
        except Exception as e:
            logger.error(f"LLM classification error: {e}")
            return 4, 0.3


def main():
    """Test LLM explainer."""
    import sys
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize explainer
    explainer = LLMExplainer(model_name="phi3:3.8b")
    
    # Test explanation generation
    test_query = "What is the clinical significance of this TP53 mutation?"
    test_evidence = [
        {
            "text": "TP53 mutations are frequently observed in cancer and are associated with poor prognosis. The R175H variant specifically disrupts DNA binding and promotes oncogenic activity.",
            "similarity": 0.82,
            "source_id": 123
        },
        {
            "text": "Patients with TP53 R175H mutations show reduced response to standard chemotherapy but may benefit from MDM2 inhibitors.",
            "similarity": 0.76,
            "source_id": 456
        }
    ]
    
    print("\n" + "="*60)
    print("Testing LLM Explanation Generation")
    print("="*60)
    
    result = explainer.generate_explanation(
        query=test_query,
        evidence_chunks=test_evidence,
        gene="TP53",
        variation="R175H",
        predicted_class=3,
        confidence=0.78
    )
    
    print(f"\n✅ Explanation Generated:")
    print(f"Confidence: {result.confidence}")
    print(f"Abstained: {result.abstained}")
    print(f"Model: {result.model_used}")
    print(f"\n{result.explanation}")
    
    # Test classification
    print("\n" + "="*60)
    print("Testing LLM Few-Shot Classification")
    print("="*60)
    
    pred_class, conf = explainer.generate_few_shot_classification(
        gene="TP53",
        variation="R175H",
        text="This mutation disrupts DNA binding and is associated with poor prognosis in multiple cancer types."
    )
    
    print(f"\n✅ Classification:")
    print(f"Predicted Class: {pred_class}")
    print(f"Confidence: {conf:.2f}")


if __name__ == "__main__":
    main()
