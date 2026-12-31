"""Package init — imports all models so Alembic can discover them."""

from trustsetu.models.ai_registry import *  # noqa: F401, F403
from trustsetu.models.evidence import *  # noqa: F401, F403
from trustsetu.models.explainmyalert import *  # noqa: F401, F403
from trustsetu.models.finance import *  # noqa: F401, F403
from trustsetu.models.identity import *  # noqa: F401, F403
from trustsetu.models.ingestion import *  # noqa: F401, F403
from trustsetu.models.integrations import *  # noqa: F401, F403
from trustsetu.models.proofextract import *  # noqa: F401, F403
from trustsetu.models.review_publication import *  # noqa: F401, F403
