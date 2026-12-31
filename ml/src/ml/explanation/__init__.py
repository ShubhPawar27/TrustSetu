"""
ExplainMyAlert Package (Phase 15.3): Evidence-grounded explanation engine,
context builder, deterministic rule templates, prompt versioning,
grounding validators, and evaluation runner.
"""
from ml.explanation.context_builder import (
    build_explanation_context,
    normalize_decimal_str,
    sanitize_untrusted_text,
)
from ml.explanation.contracts import (
    EXPLANATION_DISCLAIMER,
    EXPLANATION_SCHEMA_VERSION,
    CalculationOperand,
    EvidenceCitation,
    ExplanationContext,
    ExplanationValidationReport,
    FinancialCalculationBreakdown,
    InvalidInputExplanation,
    SourceProvenanceRef,
    StructuredExplanation,
    SupportingRecordRef,
)
from ml.explanation.engine import ExplainMyAlertEngine
from ml.explanation.prompts import (
    PROMPT_CHECKSUM,
    PROMPT_VERSION,
    build_constrained_user_prompt,
    detect_prompt_injection_signals,
)
from ml.explanation.providers import (
    BaseExplanationProvider,
    DisabledProvider,
    ProviderConfig,
    ProviderResult,
    resolve_provider,
)
from ml.explanation.templates import (
    SUPPORTED_LANGUAGES,
    TEMPLATE_VERSION,
    explain_invalid_input,
    format_inr_exact,
    generate_deterministic_explanation,
)
from ml.explanation.validators import (
    validate_explanation_grounding,
    validate_llm_candidate_payload,
)

__all__ = [
    "EXPLANATION_DISCLAIMER",
    "EXPLANATION_SCHEMA_VERSION",
    "PROMPT_CHECKSUM",
    "PROMPT_VERSION",
    "SUPPORTED_LANGUAGES",
    "TEMPLATE_VERSION",
    "BaseExplanationProvider",
    "CalculationOperand",
    "DisabledProvider",
    "EvidenceCitation",
    "ExplainMyAlertEngine",
    "ExplanationContext",
    "ExplanationValidationReport",
    "FinancialCalculationBreakdown",
    "InvalidInputExplanation",
    "ProviderConfig",
    "ProviderResult",
    "SourceProvenanceRef",
    "StructuredExplanation",
    "SupportingRecordRef",
    "build_constrained_user_prompt",
    "build_explanation_context",
    "detect_prompt_injection_signals",
    "explain_invalid_input",
    "format_inr_exact",
    "generate_deterministic_explanation",
    "normalize_decimal_str",
    "resolve_provider",
    "sanitize_untrusted_text",
    "validate_explanation_grounding",
    "validate_llm_candidate_payload",
]
