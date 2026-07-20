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
    assert settings.resolved_mcp_allowed_hosts() == [
        "127.0.0.1:*",
        "localhost:*",
        "[::1]:*",
        "agent.pillarx.app",
        "agent.pillarx.app:*",
    ]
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


def test_mcp_allowed_hosts_accepts_csv_domains() -> None:
    settings = Settings(
        mcp_allowed_hosts="agent.pillarx.app,api.example.com",
    )

    assert settings.resolved_mcp_allowed_hosts() == [
        "127.0.0.1:*",
        "localhost:*",
        "[::1]:*",
        "agent.pillarx.app",
        "agent.pillarx.app:*",
        "api.example.com",
        "api.example.com:*",
    ]


def test_mcp_allowed_hosts_cleans_full_urls() -> None:
    settings = Settings(
        mcp_allowed_hosts=" https://agent.pillarx.app/mcp/ , http://127.0.0.1:9000 ",
    )

    assert "agent.pillarx.app" in settings.resolved_mcp_allowed_hosts()
    assert "agent.pillarx.app:*" in settings.resolved_mcp_allowed_hosts()
    assert "127.0.0.1:9000" in settings.resolved_mcp_allowed_hosts()
    assert "127.0.0.1:*" in settings.resolved_mcp_allowed_hosts()


def test_mcp_dns_rebinding_protection_can_be_disabled() -> None:
    settings = Settings(mcp_dns_rebinding_protection_enabled=False)

    assert settings.mcp_dns_rebinding_protection_enabled is False
