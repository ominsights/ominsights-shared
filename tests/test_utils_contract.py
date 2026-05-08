from shared_layer.utils import (
    allow_local_provider_override,
    estimate_payload_tokens,
    estimate_text_tokens,
    env_flag_enabled,
    is_local_environment,
    safe_mongodb_target,
)


def test_environment_helpers_match_service_local_profiles(monkeypatch):
    assert is_local_environment("local")
    assert is_local_environment("development")
    assert is_local_environment("")
    assert not is_local_environment("prod")

    monkeypatch.setenv("ALLOW_LOCAL_LLM_PROVIDER_FOR_TESTS", "true")
    assert allow_local_provider_override()

    monkeypatch.setenv("CUSTOM_FLAG", "on")
    assert env_flag_enabled("CUSTOM_FLAG")

    monkeypatch.delenv("MISSING_FLAG", raising=False)
    assert env_flag_enabled("MISSING_FLAG", default=True)
    assert not env_flag_enabled("MISSING_FLAG", default=False)


def test_safe_mongodb_target_removes_credentials_and_query_params():
    uri = "mongodb+srv://user:pass@example.mongodb.net/business-service?retryWrites=true"

    assert safe_mongodb_target(uri) == "mongodb+srv://example.mongodb.net/business-service"
    assert safe_mongodb_target("not a url") == "mongodb://not a url"


def test_token_estimators_preserve_text_and_payload_heuristics():
    assert estimate_text_tokens("", minimum=0) == 0
    assert estimate_text_tokens("abcdefgh", minimum=1) == 2

    assert estimate_payload_tokens({"a": "b"}, json_serialize=True) == max(1, len('{"a": "b"}') // 4)
    assert estimate_payload_tokens({"a": "b"}, json_serialize=False) == max(1, len(str({"a": "b"})) // 4)
