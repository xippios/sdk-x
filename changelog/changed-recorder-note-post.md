- `scripts/record_fixture.py` admits a post's `author_id`, `in_reply_to_user_id`,
  `referenced_posts` and `note_post` in `post.fields`, and the same values under the guides'
  `tweet.fields`, and rewrites every string of a long post's note entities, its tags, mentions
  and URLs, but an id and a handle of the three accounts. Before the rewrite it prints the
  length of each `text`, never a text. (https://github.com/xippios/sdk-x/issues/24)
