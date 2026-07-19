"""Natural-language token research orchestration for MCP clients."""

from __future__ import annotations

import re
from collections.abc import Iterable

from token_obsession.core.models import (
    Chain,
    Opportunity,
    Strategy,
    TokenResearchIntent,
    TokenResearchReport,
)
from token_obsession.services.scoring import TokenScoringService

_ADDRESS_PATTERN = re.compile(r"0x[a-fA-F0-9]{40}")
_QUERY_LIMIT_PATTERN = re.compile(r"\b(?:top|limit|show|give me|get)\s+(\d{1,2})\b")


class TokenResearchService:
    """Route natural-language research requests into provider-backed token tools."""

    def __init__(self, scoring_service: TokenScoringService) -> None:
        self._scoring_service = scoring_service

    def research_tokens(
        self,
        query: str,
        limit: int = 10,
        chain: Chain = Chain.BASE,
    ) -> TokenResearchReport:
        """Return a consolidated token research report for a loose user request."""

        clean_query = self._clean_query(query)
        effective_limit = self._effective_limit(
            query=clean_query,
            requested_limit=limit,
        )
        intent = self._parse_intent(
            query=clean_query,
            chain=chain,
            limit=effective_limit,
        )

        if intent.action == "explain" and len(intent.token_addresses) == 1:
            explanation = self._scoring_service.explain_token(
                token_address=intent.token_addresses[0],
                strategy=intent.strategy,
            )
            tokens = [explanation.opportunity]
            report_warnings = list(explanation.risk_flags)
            summary = explanation.summary
        elif intent.token_addresses:
            comparison = self._scoring_service.compare_tokens(
                token_addresses=intent.token_addresses,
                strategy=intent.strategy,
            )
            tokens = comparison.tokens[: intent.limit]
            report_warnings = []
            summary = self._summary_for_tokens(tokens=tokens, intent=intent)
        else:
            tokens = self._scoring_service.scan_tokens(
                strategy=intent.strategy,
                limit=intent.limit,
                chain=chain,
            )
            report_warnings = []
            summary = self._summary_for_tokens(tokens=tokens, intent=intent)

        return TokenResearchReport(
            intent=intent,
            summary=summary,
            tokens=tokens,
            data_sources_used=self._data_sources_used(tokens),
            provider_plan=self._provider_plan(intent),
            warnings=self._report_warnings(
                tokens=tokens,
                extra_warnings=report_warnings,
            ),
            suggested_next_steps=self._suggested_next_steps(intent=intent, tokens=tokens),
        )

    def _parse_intent(
        self,
        query: str,
        chain: Chain,
        limit: int,
    ) -> TokenResearchIntent:
        token_addresses = self._extract_token_addresses(query)
        strategy = self._strategy_from_query(query)
        action = self._action_from_query(query=query, token_addresses=token_addresses)
        return TokenResearchIntent(
            query=query,
            chain=chain,
            strategy=strategy,
            limit=limit,
            action=action,
            token_addresses=token_addresses,
            filters=self._filters_from_query(query),
        )

    def _strategy_from_query(self, query: str) -> Strategy:
        query_lower = query.lower()
        if self._contains_any(
            query_lower,
            [
                "fresh",
                "new",
                "newly",
                "latest",
                "recent",
                "new pool",
                "launched",
                "created",
                "6h",
                "six hour",
            ],
        ):
            return Strategy.FRESH_QUALITY

        if self._contains_any(
            query_lower,
            [
                "degen",
                "moonshot",
                "high greed",
                "high risk",
                "risky",
                "casino",
                "ape",
            ],
        ):
            return Strategy.HIGH_GREED_HIGH_RISK

        if self._contains_any(
            query_lower,
            [
                "established",
                "trending",
                "trend",
                "24h",
                "day",
                "daily",
                "volume",
                "highest vol",
                "high vol",
                "traded",
            ],
        ):
            return Strategy.ESTABLISHED_TRENDING_24H

        if self._contains_any(
            query_lower,
            [
                "safe",
                "safer",
                "quality",
                "momentum",
                "low risk",
                "less risky",
                "avoid rugs",
            ],
        ):
            return Strategy.SAFER_MOMENTUM

        return Strategy.SAFER_MOMENTUM

    def _action_from_query(
        self,
        query: str,
        token_addresses: list[str],
    ) -> str:
        query_lower = query.lower()
        if len(token_addresses) == 1 and self._contains_any(
            query_lower,
            ["explain", "analyze", "analyse", "why", "details", "break down"],
        ):
            return "explain"
        if len(token_addresses) > 1 or self._contains_any(
            query_lower,
            ["compare", "versus", " vs "],
        ):
            return "compare"
        return "scan"

    def _filters_from_query(self, query: str) -> list[str]:
        query_lower = query.lower()
        filters: list[str] = []
        if self._contains_any(query_lower, ["avoid rugs", "rug", "honeypot"]):
            filters.append("risk_sensitive")
        if self._contains_any(query_lower, ["liquid", "liquidity"]):
            filters.append("liquidity_sensitive")
        if self._contains_any(query_lower, ["volume", "vol", "traded"]):
            filters.append("volume_sensitive")
        if self._contains_any(query_lower, ["fresh", "new", "latest", "recent"]):
            filters.append("freshness_sensitive")
        if self._contains_any(query_lower, ["safe", "safer", "low risk"]):
            filters.append("risk_sensitive")
        return list(dict.fromkeys(filters))

    def _provider_plan(self, intent: TokenResearchIntent) -> list[str]:
        plan = [
            f"Map natural-language request to `{intent.strategy.value}` strategy.",
        ]
        if intent.action == "scan":
            if intent.strategy == Strategy.FRESH_QUALITY:
                plan.append("Discover newest Base pools with CoinGecko Onchain.")
            elif intent.strategy == Strategy.HIGH_GREED_HIGH_RISK:
                plan.append("Discover hot short-window Base pools with CoinGecko Onchain.")
            else:
                plan.append("Discover trending Base pools with CoinGecko Onchain.")
            plan.append(
                "Enrich candidate pairs with DEX Screener liquidity, price, volume, "
                "and transaction data.",
            )
            plan.append(
                "Merge Birdeye trending evidence when a Birdeye API key is configured.",
            )
        elif intent.action == "explain":
            plan.append("Look up the requested token by address across CoinGecko and DEX Screener.")
            plan.append(
                "Score the token with the selected strategy and expose supporting warnings.",
            )
        else:
            plan.append(
                "Look up each requested token address and rank them with the selected "
                "strategy.",
            )
            plan.append("Use DEX Screener enrichment and Birdeye evidence when available.")
        return plan

    def _summary_for_tokens(
        self,
        tokens: list[Opportunity],
        intent: TokenResearchIntent,
    ) -> str:
        if not tokens:
            return (
                f"No Base tokens matched the `{intent.strategy.value}` strategy for "
                "this request."
            )

        leader = tokens[0]
        return (
            f"Found {len(tokens)} Base token candidate(s) for `{intent.strategy.value}`. "
            f"Top result is {leader.symbol} ({leader.token_address}) with score "
            f"{leader.opportunity_score:.2f}/10, risk {leader.risk_score:.2f}/10, "
            f"liquidity ${leader.liquidity_usd:,.0f}, and 1h volume "
            f"${leader.volume_1h_usd:,.0f}."
        )

    def _suggested_next_steps(
        self,
        intent: TokenResearchIntent,
        tokens: list[Opportunity],
    ) -> list[str]:
        if not tokens:
            return [
                "Try a broader strategy such as `safer_momentum` or raise the limit.",
            ]

        top_addresses = ", ".join(token.token_address for token in tokens[:3])
        next_steps = [
            f"Run `explain_token` on the strongest candidate(s): {top_addresses}.",
            "Check contract ownership, taxes, holders, and top-wallet concentration before buying.",
        ]
        if intent.strategy == Strategy.FRESH_QUALITY:
            next_steps.append(
                "Treat fresh pools as high-risk until age, liquidity, and holder "
                "distribution improve.",
            )
        return next_steps

    def _report_warnings(
        self,
        tokens: list[Opportunity],
        extra_warnings: list[str],
    ) -> list[str]:
        warnings = list(extra_warnings)
        for token in tokens:
            warnings.extend(token.warnings)
        return list(dict.fromkeys(warning for warning in warnings if warning))

    def _data_sources_used(self, tokens: Iterable[Opportunity]) -> list[str]:
        source_names: list[str] = []
        for token in tokens:
            source_names.extend(token.data_source.split("+"))
        return list(dict.fromkeys(source for source in source_names if source))

    def _extract_token_addresses(self, query: str) -> list[str]:
        return list(
            dict.fromkeys(
                match.group(0).lower() for match in _ADDRESS_PATTERN.finditer(query)
            ),
        )

    def _effective_limit(self, query: str, requested_limit: int) -> int:
        bounded_requested_limit = max(1, min(requested_limit, 50))
        match = _QUERY_LIMIT_PATTERN.search(query.lower())
        if match is None:
            return bounded_requested_limit
        return max(1, min(int(match.group(1)), 50))

    def _clean_query(self, query: str) -> str:
        normalized = " ".join(query.strip().split())
        if not normalized:
            raise ValueError("query cannot be empty")
        return normalized

    def _contains_any(self, value: str, needles: list[str]) -> bool:
        return any(needle in value for needle in needles)
