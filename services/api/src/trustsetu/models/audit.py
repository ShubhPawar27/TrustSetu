"""
Re-export AuditEvent from review_publication to avoid duplicate Base model declaration.
"""

from trustsetu.models.review_publication import AuditEvent

__all__ = ["AuditEvent"]
