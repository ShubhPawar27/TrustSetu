"""
ExplainMyAlert Orchestration Engine (Phase 15.3, Steps 6, 15, 19-20).

Coordinates:
1. Authoritative deterministic baseline explanation generation (always available).
2. Optional LLM enhancement ONLY when explicitly configured, permitted by privacy gate,
   and passed through strict post-generation grounding validation.
3. Safe fail-closed deterministic fallback with explicit fallback_reason recording.
"""
from __future__ import annotations

from typing import Optional

from ml.explanation.contracts import (
    ExplanationContext,
    ExplanationValidationReport,
    StructuredExplanation,
)
from ml.explanation.prompts import PROMPT_VERSION, build_constrained_user_prompt
from ml.explanation.providers import BaseExplanationProvider, DisabledProvider
from ml.explanation.templates import generate_deterministic_explanation
from ml.explanation.validators import (
    validate_explanation_grounding,
    validate_llm_candidate_payload,
)


class ExplainMyAlertEngine:
    """Produces validated, evidence-grounded explanations with automatic safe fallback."""

    def __init__(self, provider: Optional[BaseExplanationProvider] = None) -> None:
        self.provider: BaseExplanationProvider = provider or DisabledProvider()

    def explain(
        self,
        context: ExplanationContext,
        *,
        language: str = "en",
        use_optional_llm: bool = False,
    ) -> tuple[StructuredExplanation, ExplanationValidationReport]:
        """
        Generate and validate an explanation.
        When use_optional_llm=False (default) or provider fails/fails validation, returns
        the verified deterministic explanation with explicit validation/fallback provenance.
        """
        det_exp = generate_deterministic_explanation(context, language=language)
        det_report = validate_explanation_grounding(det_exp, context)

        if not use_optional_llm or isinstance(self.provider, DisabledProvider) or not self.provider.config.enabled:
            if use_optional_llm:
                fb_code = (
                    getattr(self.provider, "_reason", None)
                    or "provider_disabled"
                )
                det_exp = det_exp.model_copy(
                    update={
                        "generation_method": "deterministic_fallback",
                        "fallback_reason": fb_code,
                    }
                )
            return det_exp, det_report

        prompt_bundle = build_constrained_user_prompt(context, target_language=det_exp.language)
        prov_res = self.provider.generate_structured_json(
            system_prompt=prompt_bundle["system_prompt"],
            user_message=prompt_bundle["user_message"],
        )

        if not prov_res.ok or not prov_res.raw_payload:
            fb_exp = det_exp.model_copy(
                update={
                    "generation_method": "deterministic_fallback",
                    "validation_status": "failed_fallback_applied",
                    "fallback_reason": prov_res.error_code or "provider_error",
                    "prompt_version": PROMPT_VERSION,
                    "provider_name": prov_res.provider_name,
                    "model_version": prov_res.model_version,
                }
            )
            return fb_exp, det_report

        try:
            llm_candidate, llm_report = validate_llm_candidate_payload(
                prov_res.raw_payload,
                context,
                base_deterministic=det_exp,
                prompt_version=PROMPT_VERSION,
                model_version=prov_res.model_version or "unknown",
                provider_name=prov_res.provider_name,
            )
        except ValueError as exc:
            fb_exp = det_exp.model_copy(
                update={
                    "generation_method": "deterministic_fallback",
                    "validation_status": "failed_fallback_applied",
                    "fallback_reason": str(exc),
                    "prompt_version": PROMPT_VERSION,
                    "provider_name": prov_res.provider_name,
                    "model_version": prov_res.model_version,
                }
            )
            return fb_exp, det_report

        if not llm_report.is_valid:
            fb_exp = det_exp.model_copy(
                update={
                    "generation_method": "deterministic_fallback",
                    "validation_status": "failed_fallback_applied",
                    "fallback_reason": f"grounding_validation_failed:{';'.join(llm_report.violations[:3])}",
                    "prompt_version": PROMPT_VERSION,
                    "provider_name": prov_res.provider_name,
                    "model_version": prov_res.model_version,
                }
            )
            return fb_exp, llm_report

        return llm_candidate, llm_report
