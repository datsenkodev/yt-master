import dataclasses, os


class PostingError(Exception):
    """A platform refused or failed a step. The message says which step and what came back."""


@dataclasses.dataclass
class Post:
    id: str
    platform: str
    file: str
    title: str = ""            # YouTube title; TikTok direct-post caption falls back to it
    caption: str = ""          # description / caption text, hashtags included
    tags: list = dataclasses.field(default_factory=list)   # YouTube only
    privacy: str = "public"    # youtube: public|unlisted|private; tiktok direct: see creator_info
    publish_at: str = ""       # YouTube only: RFC 3339 UTC; forces private until then
    options: dict = dataclasses.field(default_factory=dict)  # per-platform extras

    @classmethod
    def from_dict(cls, d):
        known = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in known})

    def check_file(self):
        if not os.path.isfile(self.file):
            raise PostingError(f"{self.id}: file missing: {self.file}")
        return os.path.getsize(self.file)


@dataclasses.dataclass
class Result:
    remote_id: str
    url: str = ""
    note: str = ""   # e.g. "waiting in your TikTok inbox"


class Adapter:
    name = ""

    def ready(self):
        """Return a list of missing setup items (empty when this platform can post)."""
        raise NotImplementedError

    def describe(self, post):
        """One line saying what publish() would do, for dry runs."""
        raise NotImplementedError

    def publish(self, post):
        raise NotImplementedError
