from tests.clients.api_client import ApiClient

# Test-only credential for throwaway users in the isolated test database.
TEST_PASSWORD = "Bible-Stories-Test-123"

WORKSHEET_TYPES = [
    "fill_in_blanks",
    "match_following",
    "multiple_choice",
    "true_false",
    "word_search",
    "verse_tracing",
    "handwriting",
    "coloring",
]


def generate_story(client: ApiClient, **overrides) -> dict:
    body = {"bible_reference": "Daniel 6", "age_group": "6-8", **overrides}
    response = client.post("/api/stories/generate/", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def generate_worksheet(client: ApiClient, story_id: int, worksheet_type: str = "multiple_choice"):
    response = client.post(
        "/api/worksheets/generate/", json={"story": story_id, "worksheet_type": worksheet_type}
    )
    assert response.status_code == 201, response.text
    return response.json()


def ids(page: dict) -> list[int]:
    return [item["id"] for item in page["results"]]
