from functools import wraps

from flask import abort
from flask_login import current_user


def workspace_member_required(roles=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            workspace_id = kwargs.get("workspace_id")
            if workspace_id is None:
                from flask import session
                workspace_id = session.get("active_workspace_id")

            membership = next(
                (
                    item
                    for item in current_user.memberships
                    if item.workspace_id == workspace_id and item.is_active
                ),
                None,
            )
            if not membership:
                abort(403)
            if roles and membership.role not in roles:
                abort(403)
            return view(*args, membership=membership, **kwargs)
        return wrapped
    return decorator
