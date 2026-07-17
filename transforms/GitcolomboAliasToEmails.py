from maltego_trx.maltego import MaltegoMsg, MaltegoTransform
from maltego_trx.transform import DiscoverableTransform

from ._common import investigate_account


class GitcolomboAliasToEmails(DiscoverableTransform):
    """Alias (GitHub username) -> emails behind the account."""

    @classmethod
    def create_entities(cls, request: MaltegoMsg, response: MaltegoTransform):
        username = request.getProperty("alias") or request.Value
        investigate_account(response, username)
