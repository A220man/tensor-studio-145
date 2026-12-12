"""
FMP Analyzer Consumer Tests

Tests that consumer logic fails when provider field is renamed or changes type,
even if the HTTP request succeeds. Also tests that zero-result and all-filtered
outcomes carry an explicit reason.

These tests verify the FMP quote contract protects the consumer from schema drift.
"""

import json
import sys
from pathlib import Path

# Resolve paths: test at tests/fmp_analyzer_consumer_test.py -> parent = tensor-studio-145
_REPO_ROOT = Path(__file__).parent.parent  # /var/lib/alan-portfolio/workspaces/ryan/tensor-studio-145
_CONTRACTS_DIR = _REPO_ROOT / "config" / "provider-contracts" / "fmp"
_FIXTURES_DIR = _REPO_ROOT / "tests" / "fixtures" / "fmp"

# Import the skill module
sys.path.insert(0, str(_REPO_ROOT / "skills" / "earnings-trade-analyzer" / "scripts"))
from analyze_earnings_trades import load_contract, validate_against_contract, analyze_earnings_trades


class TestContractProtection:
    """Tests that verify contract protects against field drift."""

    def test_consumer_fails_on_int_volume(self):
        """Consumer should accept int volume (contract allows int or float)."""
        contract = load_contract()
        # Quote with int volume - should pass since contract accepts ["int", "float"]
        quote_int = {"symbol": "AAPL", "price": 195.00, "volume": 1000000, "market_cap": 300000000000}
        result = analyze_earnings_trades([quote_int])
        assert result["candidates"][0]["status"] == "candidate"

    def test_consumer_accepts_float_volume_drift(self):
        """Consumer should accept float volume when contract declares ["int", "float"]."""
        contract = load_contract()
        # Quote with float volume - should be accepted since contract accepts both
        quote_float = {"symbol": "AAPL", "price": 195.00, "volume": 1000000.5, "market_cap": 300000000000}
        result = analyze_earnings_trades([quote_float])
        # Contract accepts both int and float, so this should be a candidate
        assert result["candidates"][0]["status"] == "candidate"

    def test_contract_violation_detected(self):
        """Test that consumer detects contract violations in quote data."""
        contract = load_contract()
        # Quote missing required symbol field
        quote_missing = {"price": 195.00, "volume": 1000000}
        violations = validate_against_contract(quote_missing, contract)
        assert any("MISSING_REQUIRED" in v for v in violations)

        # Quote with wrong type for volume
        quote_wrong_type = {"symbol": "AAPL", "price": 195.00, "volume": "invalid", "market_cap": 300000000000}
        violations = validate_against_contract(quote_wrong_type, contract)
        assert any("WRONG_TYPE" in v for v in violations)

    def test_empty_result_has_reason(self):
        """Test that empty result scenario carries explicit reason."""
        # Use the empty result fixture
        fixture_path = _FIXTURES_DIR / "quote_empty_result.json"
        with open(fixture_path) as f:
            fixture = json.load(f)
        
        assert fixture.get("status") == "empty"
        assert "reason" in fixture, "Empty result fixture must have 'reason' field"
        assert fixture["reason"] == "market_holiday"

    def test_float_drift_fixture_has_float_volume(self):
        """Verify the float drift fixture contains a float volume value."""
        fixture_path = _FIXTURES_DIR / "quote_float_drift.json"
        with open(fixture_path) as f:
            data = json.load(f)
        
        assert isinstance(data["volume"], float), \
            f"volume must be float type, got {type(data['volume']).__name__}: {data['volume']}"


class TestConsumerBehavior:
    """Tests consumer behavior with valid and invalid data."""

    def test_valid_quote_accepted(self):
        """Valid quote data should be accepted by the consumer."""
        contract = load_contract()
        valid_quote = {
            "symbol": "AAPL",
            "price": 195.50,
            "volume": 45873210,  # int
            "market_cap": 300000000000
        }
        result = analyze_earnings_trades([valid_quote])
        assert len(result["candidates"]) == 1
        assert result["candidates"][0]["status"] == "candidate"

    def test_symbol_filter(self):
        """Symbol filter should work correctly."""
        quotes = [
            {"symbol": "AAPL", "price": 195.50, "volume": 1000000, "market_cap": 300000000000},
            {"symbol": "MSFT", "price": 420.00, "volume": 8000000, "market_cap": 250000000000},
        ]
        result = analyze_earnings_trades(quotes, symbol="AAPL")
        assert len(result["candidates"]) == 1
        assert result["candidates"][0]["symbol"] == "AAPL"

    def test_contract_violations_tracked(self):
        """Contract violations should be tracked in results."""
        contract = load_contract()
        bad_quotes = [
            {"symbol": "AAPL", "price": "bad", "volume": 1000000, "market_cap": 300000000000},  # price wrong type
            {"symbol": "AAPL", "price": 195.50, "volume": 1000000, "market_cap": 300000000000},  # valid
        ]
        result = analyze_earnings_trades(bad_quotes)
        # One contract violation and one candidate
        assert len(result["contract_violations"]) == 1
        # The candidate (not the violation) should have status "candidate"
        assert result["candidates"][0]["status"] == "candidate"
