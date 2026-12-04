"""Public API: ``__version__`` and the task functions re-exported here (conventions §2).

Upstream: X API v2. Each task returns ``Result[T]``, ``T`` the page X answers with, whose
models are re-exported too, with the parameter enum ``Granularity``; the endpoint wrappers
are ``xippios.x.api``.
"""

from xippios.x._version import __version__
from xippios.x.models import (
    GetListsMembersResponse,
    GetListsPostsResponse,
    GetPostsByIdsResponse,
    GetPostsCountsAllResponse,
    GetPostsCountsRecentResponse,
    GetUsageCreditsResponse,
    GetUsageResponse,
    GetUsersByIdsResponse,
    GetUsersByUsernamesResponse,
    GetUsersFollowedListsResponse,
    GetUsersOwnedListsResponse,
    GetUsersPostsResponse,
    Granularity,
    List,
    Post,
    Problem,
    SearchPostsRecentResponse,
    Usage,
    User,
)
from xippios.x.tasks import (
    count_posts,
    count_recent_posts,
    get_list_members,
    get_list_posts,
    get_posts,
    get_usage,
    get_usage_credits,
    get_user_owned_lists,
    get_user_posts,
    get_users,
    get_users_by_ids,
    search_recent_posts,
)

__all__ = [
    "GetListsMembersResponse",
    "GetListsPostsResponse",
    "GetPostsByIdsResponse",
    "GetPostsCountsAllResponse",
    "GetPostsCountsRecentResponse",
    "GetUsageCreditsResponse",
    "GetUsageResponse",
    "GetUsersByIdsResponse",
    "GetUsersByUsernamesResponse",
    "GetUsersFollowedListsResponse",
    "GetUsersOwnedListsResponse",
    "GetUsersPostsResponse",
    "Granularity",
    "List",
    "Post",
    "Problem",
    "SearchPostsRecentResponse",
    "Usage",
    "User",
    "__version__",
    "count_posts",
    "count_recent_posts",
    "get_list_members",
    "get_list_posts",
    "get_posts",
    "get_usage",
    "get_usage_credits",
    "get_user_owned_lists",
    "get_user_posts",
    "get_users",
    "get_users_by_ids",
    "search_recent_posts",
]
