from maltego_trx.maltego import MaltegoMsg, MaltegoTransform
from maltego_trx.transform import DiscoverableTransform

from ._common import investigate_account, username_from_url


class GitcolomboAccountUrlToEmails(DiscoverableTransform):
    """URL to a GitHub account -> emails behind the account."""

    @classmethod
    def create_entities(cls, request: MaltegoMsg, response: MaltegoTransform):
        url = request.getProperty("url") or request.Value
        investigate_account(response, username_from_url(url))
