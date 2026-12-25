
import logging

from sqlalchemy.orm import Session

from app.ai.ai_evaluator import AIEvaluator
from app.database.models import LeadEvaluation
from app.schemas.lead import LeadEvaluationRequest
from app.schemas.response import LeadEvaluationResponse
from app.scoring.calculator import calculate_score


logger = logging.getLogger("clc_lead_engine")


def build_evaluator_payload(
    lead: LeadEvaluationRequest,
) -> dict:

    data = lead.model_dump(
        mode="json",
        exclude_none=True,
    )

    data.pop("personal_information", None)

    education_work = data.get("education_work", {})

    professional = education_work.get("working_professional")

    if professional:
        professional.pop("current_salary", None)

    return {
        "education_work": education_work,
        "candidate_goals": data.get("candidate_goals", {}),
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

    record = LeadEvaluation(
        original_input=original_data,
        evaluation_status="processing",
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    try:
        candidate_data = build_evaluator_payload(lead)

        ai_result = evaluator.evaluate_candidate(candidate_data)

        scoring_result = calculate_score(
            ai_result.model_dump()
        )

        record.ai_evaluation = ai_result.model_dump()
        record.final_score = scoring_result.score
        record.label = scoring_result.label
        record.coverage = scoring_result.coverage

        record.manual_review_required = (
            scoring_result.manual_review_required
            or ai_result.manual_review_recommended
            or bool(ai_result.contradictions)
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
            record.id,
        )

        # Record failure separately after rollback.
        failed_record = db.get(LeadEvaluation, record.id)

        if failed_record:
            failed_record.evaluation_status = "failed"
            db.commit()

        raise
