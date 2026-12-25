
from app.schemas.lead import LeadEvaluationRequest
from app.services.lead_service import build_evaluator_payload


def test_personal_information_excluded():
    lead = LeadEvaluationRequest(
        personal_information={
            "full_name": "Test Candidate",
            "mobile": "9876543210",
            "email": "test@example.com",
            "city": "Agra",
            "gender": "Male",
        },
        education_work={
            "working_professional": {
                "work_category": "technical",
                "job_role": "Developer",
                "current_salary": "50000",
            }
        },
        candidate_goals={
            "main_goal": "get_job_in_ai_data",
            "interested_program": "generative_ai_llms",
            "joining_timeline": "immediately",
        },
    )

    payload = build_evaluator_payload(lead)

    assert "personal_information" not in payload

    professional = payload["education_work"]["working_professional"]

    assert "current_salary" not in professional
    assert professional["job_role"] == "Developer"


def test_candidate_goal_data_is_preserved():
    lead = LeadEvaluationRequest(
        candidate_goals={
            "main_goal": "learn_new_skill",
            "interested_program": "python_with_ai",
            "joining_timeline": "within_1_month",
            "additional_question": "Please explain the course.",
        }
    )

    payload = build_evaluator_payload(lead)

    assert payload["candidate_goals"]["main_goal"] == "learn_new_skill"
    assert payload["candidate_goals"]["additional_question"] == (
        "Please explain the course."
    )
