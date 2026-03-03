"""YouTube OAuth2 authentication manager."""

import logging
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from shorts_maker.config import settings

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


class YouTubeAuth:
    """Manage YouTube OAuth2 credentials."""

    def __init__(
        self,
        client_secrets_path: str | None = None,
        token_path: str | None = None,
    ):
        self.client_secrets_path = client_secrets_path or settings.youtube_client_secrets_path
        self.token_path = token_path or settings.youtube_token_path

    def get_credentials(self) -> Credentials:
        """Load saved token or run OAuth flow to get new credentials."""
        creds = None
        token_file = Path(self.token_path)

        if token_file.exists():
            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired YouTube token")
            creds.refresh(Request())
        elif not creds or not creds.valid:
            if not Path(self.client_secrets_path).exists():
                raise FileNotFoundError(
                    f"Client secrets not found: {self.client_secrets_path}. "
                    "Download from Google Cloud Console."
                )
            logger.info("Running YouTube OAuth flow")
            flow = InstalledAppFlow.from_client_secrets_file(self.client_secrets_path, SCOPES)
            creds = flow.run_local_server(port=0)

        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json())
        return creds

    def is_authenticated(self) -> bool:
        """Check if valid credentials exist."""
        try:
            creds = self.get_credentials()
            return creds is not None and creds.valid
        except Exception:
            return False
