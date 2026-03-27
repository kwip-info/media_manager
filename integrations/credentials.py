"""Vault-backed credential storage helpers for platform integrations."""


def store_platform_credentials(vault, principal_id, platform, credentials_dict):
    """Store platform credentials in the Scoped vault.

    Returns the secret reference ID.
    """
    secret = vault.create_secret(
        name=f"{platform}_credentials",
        value=str(credentials_dict),
        owner_id=principal_id,
        secret_type="oauth_token",
    )
    return secret.id


def retrieve_platform_credentials(vault, principal_id, secret_ref_id):
    """Retrieve platform credentials from the Scoped vault.

    Returns the credential string or None.
    """
    try:
        secret = vault.retrieve_secret(secret_ref_id, accessor_id=principal_id)
        return secret.value if secret else None
    except Exception:
        return None
