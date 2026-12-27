from unittest.mock import Mock, patch

import pytest
import requests

from data_pipeline.collectors.google_collector import (
    GoogleCollector
)

# ----------------------------------------
# Test fixtures
# ----------------------------------------

@pytest.fixture
def collector(monkeypatch):

    monkeypatch.setenv(
        "GOOGLE_MAPS_API_KEY",
        "fake-test-key"
    )

    monkeypatch.setattr(
        "data_pipeline.collectors.google_collector.time.sleep",
        lambda _: None
    )

    return GoogleCollector()

def make_response(
    places=None,
    next_token=None,
    status_code=200
):

    response = Mock()
    response.status_code = status_code

    data = {
        "places": places or []
    }

    if next_token is not None:
        data["nextPageToken"] = next_token

    response.json.return_value = data

    if status_code >= 400:
        response.raise_for_status.side_effect = (
            requests.HTTPError(
                f"HTTP {status_code}",
                response=response
            )
        )

    return response

# ----------------------------------------
# Basic validation
# ----------------------------------------

def test_provider(collector):

    assert collector.provider == "google_maps"

def test_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "GOOGLE_MAPS_API_KEY",
        raising=False
    )

    with patch(
        "data_pipeline.collectors.google_collector.load_dotenv"
    ):
        with pytest.raises(ValueError):
            GoogleCollector()

def test_empty_query(collector):

    with pytest.raises(ValueError):
        collector.collect("   ")

# ----------------------------------------
# Collection and pagination
# ----------------------------------------

@patch("requests.post")
def test_successful_collection(mock_post, collector):

    mock_post.return_value = make_response(
        [{"id": "test-001"}]
    )

    results = collector.collect("test query")

    assert len(results) == 1
    assert collector.request_count == 1

@patch("requests.post")
def test_multiple_pages(mock_post, collector):

    mock_post.side_effect = [
        make_response(
            [{"id": "test-001"}],
            next_token="token-A"
        ),
        make_response(
            [{"id": "test-002"}]
        )
    ]

    results = collector.collect("test query")

    assert len(results) == 2
    assert collector.request_count == 2

    first_body = (
        mock_post.call_args_list[0].kwargs["json"]
    )

    second_body = (
        mock_post.call_args_list[1].kwargs["json"]
    )

    assert "pageToken" not in first_body
    assert second_body["pageToken"] == "token-A"

@patch("requests.post")
def test_no_next_token(mock_post, collector):

    mock_post.return_value = make_response(
        [{"id": "test-001"}]
    )

    collector.collect("test query")

    assert mock_post.call_count == 1

@patch("requests.post")
def test_empty_results(mock_post, collector):

    mock_post.return_value = make_response(
        [],
        next_token="token-A"
    )

    results = collector.collect("test query")

    assert results == []
    assert mock_post.call_count == 1

# ----------------------------------------
# Retry and error handling
# ----------------------------------------

@patch("requests.post")
def test_timeout_retry_success(mock_post, collector):

    mock_post.side_effect = [
        requests.Timeout(),
        make_response([{"id": "test-001"}])
    ]

    results = collector.collect("test query")

    assert len(results) == 1
    assert collector.request_count == 2

@patch("requests.post")
def test_timeout_retry_exhausted(mock_post, collector):

    mock_post.side_effect = requests.Timeout()

    with pytest.raises(requests.Timeout):
        collector.collect("test query")

    assert mock_post.call_count == 3

@patch("requests.post")
def test_server_error_retry(mock_post, collector):

    mock_post.side_effect = [
        make_response(status_code=500),
        make_response([{"id": "test-001"}])
    ]

    results = collector.collect("test query")

    assert len(results) == 1
    assert mock_post.call_count == 2

@patch("requests.post")
def test_authentication_error(mock_post, collector):

    mock_post.return_value = make_response(
        status_code=401
    )

    with pytest.raises(requests.HTTPError):
        collector.collect("test query")

    assert mock_post.call_count == 1

@patch("requests.post")
def test_rate_limit_error(mock_post, collector):

    mock_post.return_value = make_response(
        status_code=429
    )

    with pytest.raises(requests.HTTPError):
        collector.collect("test query")

    assert mock_post.call_count == 1

# ----------------------------------------
# Budget and response validation
# ----------------------------------------

@patch("requests.post")
def test_request_budget(mock_post, collector):

    collector.MAX_REQUESTS = 1

    mock_post.return_value = make_response(
        [{"id": "test-001"}],
        next_token="token-A"
    )

    with pytest.raises(
        RuntimeError,
        match="Request budget exceeded"
    ):
        collector.collect("test query")

    assert mock_post.call_count == 1

@patch("requests.post")
def test_invalid_response(mock_post, collector):

    response = make_response()

    response.json.return_value = {
        "places": "invalid"
    }

    mock_post.return_value = response

    with pytest.raises(ValueError):
        collector.collect("test query")

@patch("requests.post")
def test_max_pages(mock_post, collector):

    mock_post.side_effect = [
        make_response(
            [{"id": "test-001"}],
            next_token="token-A"
        ),
        make_response(
            [{"id": "test-002"}],
            next_token="token-B"
        ),
        make_response(
            [{"id": "test-003"}],
            next_token="token-C"
        )
    ]

    results = collector.collect("test query")

    assert mock_post.call_count == 3
    assert len(results) == 3

# ----------------------------------------
# Google-specific tests
# ----------------------------------------

@patch("requests.post")
def test_repeated_pagination_token(
    mock_post,
    collector
):

    mock_post.side_effect = [
        make_response(
            [{"id": "test-001"}],
            next_token="token-A"
        ),
        make_response(
            [{"id": "test-002"}],
            next_token="token-A"
        )
    ]

    with pytest.raises(
        RuntimeError,
        match="Repeated pagination token"
    ):
        collector.collect("test query")

    assert mock_post.call_count == 2

@patch("requests.post")
def test_invalid_pagination_token(
    mock_post,
    collector
):

    mock_post.return_value = make_response(
        [{"id": "test-001"}],
        next_token=123
    )

    with pytest.raises(
        ValueError,
        match="Invalid pagination token"
    ):
        collector.collect("test query")

@patch("requests.post")
def test_field_mask(mock_post, collector):

    mock_post.return_value = make_response(
        [{"id": "test-001"}]
    )

    collector.collect("test query")

    headers = mock_post.call_args.kwargs["headers"]

    actual_fields = set(
        headers["X-Goog-FieldMask"].split(",")
    )

    allowed_fields = {
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.primaryType",
        "places.businessStatus",
        "places.googleMapsUri",
        "nextPageToken"
    }

    assert actual_fields == allowed_fields