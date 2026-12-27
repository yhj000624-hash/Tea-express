from unittest.mock import Mock, patch

import pytest
import requests

from data_pipeline.collectors.kakao_collector import (
    KakaoCollector
)

# ----------------------------------------
# Test fixtures
# ----------------------------------------

@pytest.fixture
def collector(monkeypatch):

    monkeypatch.setenv(
        "KAKAO_REST_API_KEY",
        "fake-test-key"
    )

    monkeypatch.setattr(
        "data_pipeline.collectors.kakao_collector.time.sleep",
        lambda _: None
    )

    return KakaoCollector()

def make_response(
    documents=None,
    is_end=True,
    status_code=200
):

    response = Mock()
    response.status_code = status_code

    response.json.return_value = {
        "documents": documents or [],
        "meta": {
            "is_end": is_end
        }
    }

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

    assert collector.provider == "kakao_map"

def test_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "KAKAO_REST_API_KEY",
        raising=False
    )

    with patch(
        "data_pipeline.collectors.kakao_collector.load_dotenv"
    ):
        with pytest.raises(ValueError):
            KakaoCollector()

def test_empty_query(collector):

    with pytest.raises(ValueError):
        collector.collect("   ")

# ----------------------------------------
# Collection and pagination
# ----------------------------------------

@patch("requests.get")
def test_successful_collection(mock_get, collector):

    mock_get.return_value = make_response(
        documents=[{"id": "test-001"}]
    )

    results = collector.collect("test query")

    assert len(results) == 1
    assert collector.request_count == 1

@patch("requests.get")
def test_multiple_pages(mock_get, collector):

    mock_get.side_effect = [
        make_response(
            [{"id": "test-001"}],
            is_end=False
        ),
        make_response(
            [{"id": "test-002"}],
            is_end=True
        )
    ]

    results = collector.collect("test query")

    assert len(results) == 2
    assert collector.request_count == 2

    assert mock_get.call_args_list[0].kwargs["params"]["page"] == 1
    assert mock_get.call_args_list[1].kwargs["params"]["page"] == 2

@patch("requests.get")
def test_last_page_stops_collection(mock_get, collector):

    mock_get.return_value = make_response(
        [{"id": "test-001"}],
        is_end=True
    )

    collector.collect("test query")

    assert mock_get.call_count == 1

@patch("requests.get")
def test_empty_results(mock_get, collector):

    mock_get.return_value = make_response(
        [],
        is_end=False
    )

    results = collector.collect("test query")

    assert results == []
    assert mock_get.call_count == 1

# ----------------------------------------
# Retry and error handling
# ----------------------------------------

@patch("requests.get")
def test_timeout_retry_success(mock_get, collector):

    mock_get.side_effect = [
        requests.Timeout(),
        make_response([{"id": "test-001"}])
    ]

    results = collector.collect("test query")

    assert len(results) == 1
    assert collector.request_count == 2

@patch("requests.get")
def test_timeout_retry_exhausted(mock_get, collector):

    mock_get.side_effect = requests.Timeout()

    with pytest.raises(requests.Timeout):
        collector.collect("test query")

    assert mock_get.call_count == 3

@patch("requests.get")
def test_server_error_retry(mock_get, collector):

    mock_get.side_effect = [
        make_response(status_code=500),
        make_response([{"id": "test-001"}])
    ]

    results = collector.collect("test query")

    assert len(results) == 1
    assert mock_get.call_count == 2

@patch("requests.get")
def test_authentication_error(mock_get, collector):

    mock_get.return_value = make_response(
        status_code=401
    )

    with pytest.raises(requests.HTTPError):
        collector.collect("test query")

    assert mock_get.call_count == 1

@patch("requests.get")
def test_rate_limit_error(mock_get, collector):

    mock_get.return_value = make_response(
        status_code=429
    )

    with pytest.raises(requests.HTTPError):
        collector.collect("test query")

    assert mock_get.call_count == 1

# ----------------------------------------
# Budget and response validation
# ----------------------------------------

@patch("requests.get")
def test_request_budget(mock_get, collector):

    collector.MAX_REQUESTS = 1

    mock_get.return_value = make_response(
        [{"id": "test-001"}],
        is_end=False
    )

    with pytest.raises(
        RuntimeError,
        match="Request budget exceeded"
    ):
        collector.collect("test query")

    assert mock_get.call_count == 1

@patch("requests.get")
def test_invalid_response(mock_get, collector):

    response = make_response()

    response.json.return_value = {
        "documents": "invalid",
        "meta": {"is_end": True}
    }

    mock_get.return_value = response

    with pytest.raises(ValueError):
        collector.collect("test query")

@patch("requests.get")
def test_max_pages(mock_get, collector):

    mock_get.return_value = make_response(
        [{"id": "test-001"}],
        is_end=False
    )

    results = collector.collect("test query")

    assert mock_get.call_count == 3
    assert len(results) == 3