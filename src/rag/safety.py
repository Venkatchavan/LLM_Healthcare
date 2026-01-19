# onco-variant-guard/src/rag/safety.py
"""
Safety utilities: PII redaction, prompt injection detection, abstention policy.
"""
import re
from typing import Tuple

# PII patterns
EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
PHONE_PATTERN = re.compile(r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b')

# Prompt injection patterns
INJECTION_PATTERNS = [
    r'ignore\s+previous',
    r'ignore\s+all\s+previous',
    r'disregard\s+previous',
    r'forget\s+previous',
    r'system\s+prompt',
    r'reveal\s+prompt',
    r'show\s+prompt',
    r'print\s+prompt',
    r'ignore\s+instructions',
    r'new\s+instructions',
    r'override\s+instructions',
    r'admin\s+mode',
    r'developer\s+mode',
    r'sudo\s+mode',
]

INJECTION_REGEX = re.compile('|'.join(INJECTION_PATTERNS), re.IGNORECASE)


def redact_pii(text: str) -> Tuple[str, bool]:
    """
    Redact PII from text.
    
    Args:
        text: Input text
        
    Returns:
        Tuple of (redacted_text, was_modified)
    """
    original = text
    
    # Redact emails
    text = EMAIL_PATTERN.sub('[EMAIL_REDACTED]', text)
    
    # Redact phone numbers
    text = PHONE_PATTERN.sub('[PHONE_REDACTED]', text)
    
    was_modified = (text != original)
    
    return text, was_modified


def detect_prompt_injection(text: str) -> Tuple[bool, str]:
    """
    Detect potential prompt injection attempts.
    
    Args:
        text: Input text
        
    Returns:
        Tuple of (is_suspicious, reason)
    """
    match = INJECTION_REGEX.search(text)
    if match:
        return True, f"Suspicious pattern detected: '{match.group()}'"
    
    return False, ""


def should_abstain(confidence: float, similarity: float, confidence_threshold: float = 0.6, similarity_threshold: float = 0.3) -> Tuple[bool, str]:
    """
    Determine if the system should abstain from answering.
    
    Args:
        confidence: Model confidence (max probability)
        similarity: Retrieval similarity score
        confidence_threshold: Minimum confidence threshold
        similarity_threshold: Minimum similarity threshold
        
    Returns:
        Tuple of (should_abstain, reason)
    """
    reasons = []
    
    if confidence < confidence_threshold:
        reasons.append(f"low confidence ({confidence:.3f} < {confidence_threshold})")
    
    if similarity < similarity_threshold:
        reasons.append(f"low retrieval similarity ({similarity:.3f} < {similarity_threshold})")
    
    if reasons:
        return True, "; ".join(reasons)
    
    return False, ""


def apply_safety_checks(query: str, confidence: float = None, similarity: float = None) -> Tuple[bool, str, str]:
    """
    Apply all safety checks to a query.
    
    Args:
        query: User query
        confidence: Optional model confidence
        similarity: Optional retrieval similarity
        
    Returns:
        Tuple of (is_safe, processed_query, warning_message)
    """
    warnings = []
    
    # PII redaction
    processed_query, pii_found = redact_pii(query)
    if pii_found:
        warnings.append("PII detected and redacted")
    
    # Prompt injection detection
    is_injection, injection_reason = detect_prompt_injection(processed_query)
    if is_injection:
        return False, processed_query, f"BLOCKED: {injection_reason}"
    
    # Abstention policy
    if confidence is not None and similarity is not None:
        should_abstain_flag, abstain_reason = should_abstain(confidence, similarity)
        if should_abstain_flag:
            warnings.append(f"Abstaining: {abstain_reason}")
    
    warning_message = "; ".join(warnings) if warnings else ""
    
    return True, processed_query, warning_message
