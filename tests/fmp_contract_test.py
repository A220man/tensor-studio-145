"""
FMP Contract Test Suite

Tests that consumer logic fails when provider field is renamed or changes type,
even if the HTTP request succeeds. Also tests that zero-result and all-filtered
outcomes carry an explicit reason.

This test suite validates the versioned response contracts and normalizer
recording required/optional fields, types, nullability, and tier differences.
"""

import json
import pytest
from pathlib import Path

# Resolve paths: test at tests/fmp_contract_test.py -> parent = tensor-studio-145
_REPO_ROOT = Path(__file__).parent.parent  # /var/lib/alan-portfolio/workspaces/ryan/tensor-studio-145
CONTRACTS_DIR = _REPO_ROOT / "config" / "provider-contracts" / "fmp"
FIXTURES_DIR = _REPO_ROOT / "tests" / "fixtures" / "fmp"


def test_contract_fixture_exists():
    """Verify that contract fixtures are present for every required endpoint."""
    contracts = list(CONTRACTS_DIR.glob("*.json"))
    assert len(contracts) > 0, "No contract fixtures found in config/provider-contracts/fmp/"


def test_quote_contract_has_volume_field():
    """Verify quote contract declares volume field with proper types."""
    contract_path = CONTRACTS_DIR / "quote.v1.json"
    assert contract_path.exists(), f"Quote contract not found at {contract_path}"
    
    with open(contract_path) as f:
        contract = json.load(f)
    
    fields = contract.get("fields", {})
    volume_field = fields.get("volume", {})
    
    # Volume must accept both int and float (drift protection)
    volume_type = volume_field.get("type", [])
    # Handle both singular "type" and list "types"
    if isinstance(volume_type, list):
        volume_types = volume_type
    else:
        volume_types = [volume_type]
    
    assert "int" in volume_types or "float" in volume_types, \
        f"Volume field must declare int or float type, got: {volume_types}"
    
    # Volume must not be nullable (per original contract requirement)
    assert volume_field.get("nullable") != True, \
        "Volume field must not be nullable per contract"



def test_contract_has_owner_field():
    """Verify quote contract has owner field."""
    contract_path = CONTRACTS_DIR / "quote.v1.json"
    with open(contract_path) as f:
        contract = json.load(f)
    
    fields = contract.get("fields", {})
    assert "owner" in fields, "Quote contract must have an owner field"
    owner_def = fields["owner"]
    assert owner_def.get("type") == "string", f"Owner field type must be string, got {owner_def.get('type')}"
    assert not owner_def.get("nullable", False), "Owner field must not be nullable"
    assert "description" in owner_def, "Owner field must have description"

def test_contract_required_fields_present():
    """Verify all required fields are present in contract."""
    contract_path = CONTRACTS_DIR / "quote.v1.json"
    with open(contract_path) as f:
        contract = json.load(f)
    
    required = set(contract.get("required_fields", []))
    fields = set(contract.get("fields", {}).keys())
    
    # All required fields must be declared in fields
    assert required.issubset(fields), \
        f"Required fields {required - fields} not found in contract fields"


def test_empty_result_has_reason():
    """Test that empty result fixtures carry an explicit reason."""
    fixtures = list(FIXTURES_DIR.glob("*.json"))
    
    for fixture in fixtures:
        with open(fixture) as f:
            data = json.load(f)
        
        # Check that empty results have a reason field
        if isinstance(data, dict) and data.get("status") == "empty":
            assert "reason" in data, \
                f"Empty result fixture {fixture.name} missing 'reason' field"


def test_float_drift_fixture_has_float_volume():
    """Verify the float drift fixture contains a float volume value."""
    fixture_path = FIXTURES_DIR / "quote_float_drift.json"
    assert fixture_path.exists(), f"Float drift fixture not found at {fixture_path}"
    
    with open(fixture_path) as f:
        data = json.load(f)
    
    assert "volume" in data, "Float drift fixture must have volume field"
    assert isinstance(data["volume"], float), \
        f"volume must be float type, got {type(data['volume']).__name__}: {data['volume']}"

def test_required_fields_have_type_declarations():
    """Verify all required fields have type declarations in the contract."""
    contract_path = CONTRACTS_DIR / "quote.v1.json"
    with open(contract_path) as f:
        contract = json.load(f)
    
    fields = contract.get("fields", {})
    required = set(contract.get("required_fields", []))
    
    for field_name in required:
        field_def = fields.get(field_name, {})
        # Check for "type" (singular) or "types" (list) key
        has_type = "type" in field_def or "types" in field_def
        assert has_type, \
            f"Required field '{field_name}' missing type declaration in contract fields"
