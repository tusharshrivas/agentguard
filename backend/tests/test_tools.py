import pytest
from pydantic import ValidationError

from app.config import get_settings
from app.governance import target_of, validate_args
from app.schemas import (AssignLicenseArgs, CreateTicketArgs, CreateUserAccountArgs,
                         DraftReplyArgs, UpdateTicketStatusArgs)

DOM = get_settings().company_domain


def test_email_is_normalised():
    a = CreateUserAccountArgs(full_name="Sarah Johnson", email=f"  Sarah.Johnson@{DOM.upper()} ", department="marketing")
    assert a.email == f"sarah.johnson@{DOM}"


def test_foreign_email_domain_rejected():
    with pytest.raises(ValidationError):
        AssignLicenseArgs(user_email="someone@gmail.com", license="email_basic")


@pytest.mark.parametrize("bad", ["not-an-email", "a@b", f"x y@{DOM}", f"@{DOM}", ""])
def test_malformed_emails_rejected(bad):
    with pytest.raises(ValidationError):
        AssignLicenseArgs(user_email=bad, license="email_basic")


def test_extra_fields_forbidden():
    with pytest.raises(ValidationError):
        AssignLicenseArgs(user_email=f"raj@{DOM}", license="email_basic", is_admin=True)


def test_unknown_license_rejected():
    with pytest.raises(ValidationError):
        AssignLicenseArgs(user_email=f"raj@{DOM}", license="root_access")


@pytest.mark.parametrize("name", ["Sarah; DROP TABLE users", "Ignore <rules>", "1234", "A"])
def test_suspicious_names_rejected(name):
    with pytest.raises(ValidationError):
        CreateUserAccountArgs(full_name=name, email=f"x@{DOM}")


@pytest.mark.parametrize("bad", [0, -5, 1_000_000, "abc"])
def test_ticket_id_bounds(bad):
    with pytest.raises(ValidationError):
        UpdateTicketStatusArgs(ticket_id=bad, status="closed")


def test_ticket_id_accepts_llm_float():
    assert UpdateTicketStatusArgs(ticket_id=214.0, status="closed").ticket_id == 214


def test_status_is_an_enum():
    with pytest.raises(ValidationError):
        UpdateTicketStatusArgs(ticket_id=1, status="deleted")


def test_text_length_limits():
    with pytest.raises(ValidationError):
        DraftReplyArgs(ticket_id=1, body="x" * 2001)
    with pytest.raises(ValidationError):
        CreateTicketArgs(requester_email=f"a@{DOM}", subject="hi")


def test_validate_args_helper():
    model, err = validate_args("reset_password", {"user_email": f"raj@{DOM}"})
    assert err is None and model.user_email == f"raj@{DOM}"
    assert validate_args("reset_password", {"user_email": "x"})[1]
    assert validate_args("nope", {})[1] == "unknown tool 'nope'"
    assert validate_args("reset_password", "raj")[1] == "arguments must be an object"


def test_target_of():
    assert target_of({"user_email": "a@x.test"}) == "a@x.test"
    assert target_of({"ticket_id": 214}) == "ticket:214"
    assert target_of({}) is None
