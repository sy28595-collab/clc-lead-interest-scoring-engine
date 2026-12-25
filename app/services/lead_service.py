import logging

from sqlalchemy.orm import Session

from app.ai.ai_evaluator import AIEvaluator
from app.ai.prompts import PROMPT_VERSION
from app.core.config import settings
from app.database.models import LeadEvaluation
from app.schemas.lead import LeadEvaluationRequest
from app.schemas.response import LeadEvaluationResponse
from app.scoring.calculator import calculate_score
from app.scoring.weights import RULESET_VERSION

logger = logging.getLogger("clc_lead_engine")


def build_evaluator_payload(
    lead: LeadEvaluationRequest,
) -> dict:
    data = lead.model_dump(
        mode="json",
        exclude_none=True,
    )

    education_work = data.get("education_work") or {}

    professional = education_work.get("working_professional")
    if professional is not None:
        professional.pop("current_salary", None)

    goals = data.get("candidate_goals") or {}

    # Only fields approved for scoring are passed to the LLM.
    scoring_goals = {
        key: goals[key]
        for key in (
            "main_goal",
            "interested_program",
            "joining_timeline",
            "additional_question",
        )
        if key in goals
    }

    return {
        "education_work": education_work,
        "candidate_goals": scoring_goals,
    }


def evaluate_lead(
    lead: LeadEvaluationRequest,
    evaluator: AIEvaluator,
    db: Session,
) -> LeadEvaluationResponse:
    original_data = lead.model_dump(
        mode="json",
        exclude_none=True,
    )

    provider = evaluator.provider
    record = LeadEvaluation(
        original_input=original_data,
        evaluation_status="processing",
        provider_name=getattr(provider, "provider_name", settings.LLM_PROVIDER),
        model_name=getattr(provider, "model", settings.LLM_MODEL) or None,
        prompt_version=PROMPT_VERSION,
        ruleset_version=RULESET_VERSION,
    )

    db.add(record)
    db.commit()
    db.refresh(record)
    record_id = record.id

    try:
        candidate_data = build_evaluator_payload(lead)
        ai_result = evaluator.evaluate_candidate(candidate_data)

        scoring_result = calculate_score(
            ai_result.model_dump(mode="json")
        )

        record.ai_evaluation = ai_result.model_dump(mode="json")
        record.final_score = scoring_result.score
        record.label = scoring_result.label
        record.coverage = scoring_result.coverage

        # The AI prompt marks material contradictions for review.
        record.manual_review_required = (
            scoring_result.manual_review_required
            or ai_result.manual_review_recommended
        )

        record.evaluation_status = "completed"
        db.commit()

        return LeadEvaluationResponse(
            score=scoring_result.score,
            label=scoring_result.label,
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Lead evaluation failed. Record ID: %s",
            record_id,
        )

        failed_record = db.get(LeadEvaluation, record_id)
        if failed_record is not None:
            failed_record.evaluation_status = "failed"
            db.commit()

        raise
