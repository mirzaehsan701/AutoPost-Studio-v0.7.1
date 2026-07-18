from app.core.security import mask_sensitive_text, mask_token


def test_sensitive_values_are_masked() -> None:
    message = (
        "access_token=secret-token&client_secret=secret-app"
        "&app_secret=another-secret"
    )
    masked = mask_sensitive_text(message)

    assert "secret-token" not in masked
    assert "secret-app" not in masked
    assert "another-secret" not in masked
    assert masked.count("***REDACTED***") == 3
    assert mask_token("1234567890") == "1234...7890"
