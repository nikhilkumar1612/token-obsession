from token_obsession.core.config import Settings
from token_obsession.core.models import Chain, Strategy
from token_obsession.services.research import TokenResearchService
from token_obsession.services.scoring import TokenScoringService


def _research_service() -> TokenResearchService:
    scoring_service = TokenScoringService(settings=Settings())
    return TokenResearchService(scoring_service=scoring_service)


def test_research_tokens_maps_fresh_language_to_fresh_quality() -> None:
    service = _research_service()

    report = service.research_tokens(
        query="show top 3 fresh Base tokens with good liquidity",
        limit=10,
        chain=Chain.BASE,
    )

    assert report.intent.strategy == Strategy.FRESH_QUALITY
    assert report.intent.action == "scan"
    assert report.intent.limit == 3
    assert len(report.tokens) <= 3
    assert "liquidity_sensitive" in report.intent.filters
    assert report.provider_plan


def test_research_tokens_maps_degen_language_to_high_greed() -> None:
    service = _research_service()

    report = service.research_tokens(
        query="find me risky degen moonshot tokens",
        chain=Chain.BASE,
    )

    assert report.intent.strategy == Strategy.HIGH_GREED_HIGH_RISK
    assert report.intent.action == "scan"
    assert report.tokens


def test_research_tokens_explains_a_single_token_address() -> None:
    service = _research_service()

    report = service.research_tokens(
        query="explain 0x1111111111111111111111111111111111111111 for momentum",
        chain=Chain.BASE,
    )

    assert report.intent.strategy == Strategy.SAFER_MOMENTUM
    assert report.intent.action == "explain"
    assert report.intent.token_addresses == [
        "0x1111111111111111111111111111111111111111",
    ]
    assert len(report.tokens) == 1
    assert report.tokens[0].token_address == "0x1111111111111111111111111111111111111111"


def test_research_tokens_compares_multiple_token_addresses() -> None:
    service = _research_service()

    report = service.research_tokens(
        query=(
            "compare 0x1111111111111111111111111111111111111111 "
            "vs 0x4444444444444444444444444444444444444444"
        ),
        chain=Chain.BASE,
    )

    assert report.intent.action == "compare"
    assert len(report.intent.token_addresses) == 2
    assert len(report.tokens) == 2
