from uuid import uuid4

import pytest
from app.core.tenant import get_tenant_context
from fastapi import HTTPException


def test_valid_tenant_header() -> None:
    tenant_id = uuid4()
    context = get_tenant_context(str(tenant_id))
    assert context.tenant_id == tenant_id


@pytest.mark.parametrize("value", [None, "", "not-a-uuid"])
def test_invalid_tenant_header(value: str | None) -> None:
    with pytest.raises(HTTPException) as exc:
        get_tenant_context(value)
    assert exc.value.status_code == 400
