from maltego_trx.maltego import MaltegoMsg, MaltegoTransform
from maltego_trx.transform import DiscoverableTransform

from ._common import investigate_repo


class GitcolomboRepoUrlToEmails(DiscoverableTransform):
    """URL to a git repo -> emails of all committers in that repository."""

    @classmethod
    def create_entities(cls, request: MaltegoMsg, response: MaltegoTransform):
        url = request.getProperty("url") or request.Value
        investigate_repo(response, url)
