from rest_framework import status
from rest_framework.exceptions import APIException, ErrorDetail


class AIGenerationFailed(APIException):
    """The AI provider failed or returned output that did not pass validation.

    Returned as 502 with the id of the audit record so the failure can be traced.
    """

    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The AI provider did not return a valid result."
    default_code = "ai_generation_failed"

    def __init__(self, message: str, ai_request_id: int | None):
        super().__init__(detail=message)
        # Set directly so ai_request_id stays an integer in the JSON response.
        self.detail = {
            "detail": ErrorDetail(message, code=self.default_code),
            "ai_request_id": ai_request_id,
        }


class BibleTextUnavailable(APIException):
    """Scripture for the passage is not loaded (run `manage.py load_bible`)."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Bible text for this passage is not loaded yet."
    default_code = "bible_text_unavailable"
