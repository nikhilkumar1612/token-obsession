from token_obsession.core.config import Settings


def test_chrome_extension_id_builds_allowed_origin() -> None:
    settings = Settings(
        chrome_extension_id="abcdefghijklmnopabcdefghijklmnop",
        chrome_extension_origin=None,
    )

    assert (
        settings.chrome_extension_allowed_origin()
        == "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
    )
    assert (
        "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
        in settings.mcp_allowed_origins()
    )
    assert settings.cors_allowed_origins() == [
        "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
    ]


def test_chrome_extension_origin_is_cleaned() -> None:
    settings = Settings(
        chrome_extension_origin=" chrome-extension://abcdefghijklmnopabcdefghijklmnop/ ",
    )

    assert (
        settings.chrome_extension_allowed_origin()
        == "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
    )
