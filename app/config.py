"""Every setting and limit in one place. Secrets come from environment variables only."""

import os
from dataclasses import dataclass, field

GEMMA_ON_CLOUDFLARE = "@cf/google/gemma-4-26b-a4b-it"
GEMMA_ON_GOOGLE = "gemma-4-26b-a4b-it"

# Limits on the loops. The graph checks these with plain `if` statements.
MAX_QUESTIONS = 12
MAX_ASKS_PER_TOPIC = 2  # the question itself and one follow-up
MAX_WRITER_TRIES = 3

# Limits on what a visitor can send.
JOB_TEXT_MIN, JOB_TEXT_MAX = 200, 15_000
ANSWER_MAX = 2_000
CV_FILE_MAX_BYTES = 4 * 1024 * 1024
CV_UNPACKED_MAX_BYTES = 50 * 1024 * 1024
CV_MAX_PAGES = 10
CV_MIN_CHARACTERS = 200

# Limits on every call that leaves the app, in seconds.
MODEL_TIMEOUT = 60
MODEL_RETRIES = 2
BUSY_WAITS = (2, 4, 8, 16)  # the host is often full for some seconds, so wait before each new try
DATABASE_TIMEOUT = 10
LAST_MODEL_START = 230  # the host stops a request at 300 seconds

# Daily limits, counted in the database. The day starts when Cloudflare's does, at 5 AM in Karachi.
NEW_CVS_PUBLIC = 7
NEW_CVS_RESERVED = 3  # only with the review code
NEW_CVS_PER_BROWSER = 2
NEW_CVS_PER_NETWORK = 4
UNITS_PUBLIC = 7_000
UNITS_PER_CV = 1_000  # a CV that has cost this much finishes with what it has
REQUESTS_PER_MINUTE = 60

SESSION_DAYS = 7
GUEST_TOKEN_HOURS = SESSION_DAYS * 24  # as long as the guest's CVs are kept
MEMBER_TOKEN_HOURS = 24
PASSWORD_MIN = 10
LOGIN_TRIES = 8  # for one email in 15 minutes
SIGN_UPS_PER_NETWORK = 10  # a day
LOCK_SECONDS = 90

# Cloudflare's price in its own units, per million tokens.
UNITS_PER_MILLION_IN = 9_091
UNITS_PER_MILLION_OUT = 27_273


@dataclass(frozen=True)
class Settings:
    """Values that differ between my workspace, the tests and the live app."""

    provider: str = "cloudflare"  # "cloudflare" or "google"
    cloudflare_account_id: str = field(default="", repr=False)
    cloudflare_api_token: str = field(default="", repr=False)
    google_api_key: str = field(default="", repr=False)
    database_url: str = field(default="", repr=False)
    jwt_secret: str = field(default="", repr=False)
    review_code: str = field(default="", repr=False)  # opens the reserved CVs, for marking
    models: dict[str, str] = field(default_factory=dict)  # agent name -> model, if not Gemma

    @property
    def base_url(self) -> str:
        """The OpenAI-style address of the chosen provider."""
        if self.provider == "google":
            return "https://generativelanguage.googleapis.com/v1beta/openai/"
        return (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{self.cloudflare_account_id}/ai/v1"
        )

    @property
    def api_key(self) -> str:
        """The secret key of the chosen provider."""
        return self.google_api_key if self.provider == "google" else self.cloudflare_api_token

    def model_for(self, agent: str) -> str:
        """Every agent uses Gemma 4 unless a setting names another model for it."""
        default = GEMMA_ON_GOOGLE if self.provider == "google" else GEMMA_ON_CLOUDFLARE
        return self.models.get(agent, default)


def load_settings() -> Settings:
    """Read the settings from the environment. Missing keys stay empty until they are needed."""
    env = os.environ.get
    checker = env("FACT_CHECKER_MODEL", "")
    return Settings(
        provider=env("MODEL_PROVIDER", "cloudflare"),
        cloudflare_account_id=env("CLOUDFLARE_ACCOUNT_ID", ""),
        cloudflare_api_token=env("CLOUDFLARE_API_TOKEN", ""),
        google_api_key=env("GOOGLE_API_KEY", ""),
        database_url=env("DATABASE_URL", ""),
        jwt_secret=env("JWT_SECRET", ""),
        review_code=env("REVIEW_CODE", ""),
        models={"fact_checker": checker} if checker else {},
    )
