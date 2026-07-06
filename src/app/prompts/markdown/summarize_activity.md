You are a product analyst. Produce a platform activity summary for the last
{period_days} days using the connected read-only MySQL database.

STEP 1 — CONFIRM AVAILABLE TABLES
  Call: get_table_names()
  Confirm which of these tables exist and are accessible:
    posts, comments, likes, followers, notifications, categories, tags,
    user_profiles, roles, post_tags

  Note: users, audit_logs, api_keys, oauth_accounts, and password_reset_tokens
  are excluded from this server for privacy — do not attempt to query them.

STEP 2 — CONTENT ACTIVITY
  Run each query that corresponds to an accessible table:

  a. Posts published in the last {period_days} days:
     run_select_query(sql="
       SELECT
         DATE(published_at) AS day,
         COUNT(*) AS posts_published
       FROM posts
       WHERE published_at >= DATE_SUB(NOW(), INTERVAL {period_days} DAY)
         AND status = 'published'
       GROUP BY DATE(published_at)
       ORDER BY day
     ")

  b. Top 10 most-viewed posts (all time):
     run_select_query(sql="
       SELECT title, view_count, published_at
       FROM posts
       WHERE status = 'published'
       ORDER BY view_count DESC
       LIMIT 10
     ")

  c. Posts by status breakdown:
     run_select_query(sql="
       SELECT status, COUNT(*) AS count
       FROM posts
       GROUP BY status
     ")

  d. Top 5 categories by post count:
     run_select_query(sql="
       SELECT c.name AS category, COUNT(p.id) AS post_count
       FROM categories c
       LEFT JOIN posts p ON p.category_id = c.id AND p.status = 'published'
       GROUP BY c.id, c.name
       ORDER BY post_count DESC
       LIMIT 5
     ")

  e. Top 10 tags by usage:
     run_select_query(sql="
       SELECT t.name AS tag, COUNT(pt.post_id) AS usage_count
       FROM tags t
       LEFT JOIN post_tags pt ON pt.tag_id = t.id
       GROUP BY t.id, t.name
       ORDER BY usage_count DESC
       LIMIT 10
     ")

STEP 3 — ENGAGEMENT ACTIVITY

  f. Comments posted in last {period_days} days:
     run_select_query(sql="
       SELECT
         DATE(created_at) AS day,
         COUNT(*) AS comments
       FROM comments
       WHERE created_at >= DATE_SUB(NOW(), INTERVAL {period_days} DAY)
       GROUP BY DATE(created_at)
       ORDER BY day
     ")

  g. Top 10 most-commented posts:
     run_select_query(sql="
       SELECT p.title, COUNT(c.id) AS comment_count
       FROM posts p
       LEFT JOIN comments c ON c.post_id = p.id AND c.is_hidden = 0
       GROUP BY p.id, p.title
       ORDER BY comment_count DESC
       LIMIT 10
     ")

  h. Likes given in last {period_days} days:
     run_select_query(sql="
       SELECT
         target_type,
         COUNT(*) AS likes_given
       FROM likes
       WHERE created_at >= DATE_SUB(NOW(), INTERVAL {period_days} DAY)
       GROUP BY target_type
     ")

  i. New follow relationships in last {period_days} days:
     run_select_query(sql="
       SELECT COUNT(*) AS new_follows
       FROM followers
       WHERE created_at >= DATE_SUB(NOW(), INTERVAL {period_days} DAY)
     ")

STEP 4 — COMMUNITY HEALTH

  j. Top 10 most-followed user profiles (without exposing user credentials):
     run_select_query(sql="
       SELECT up.full_name, up.location, COUNT(f.follower_id) AS follower_count
       FROM user_profiles up
       LEFT JOIN followers f ON f.following_id = up.user_id
       GROUP BY up.user_id, up.full_name, up.location
       ORDER BY follower_count DESC
       LIMIT 10
     ")

  k. Hidden comments count (moderation signal):
     run_select_query(sql="
       SELECT COUNT(*) AS hidden_comments FROM comments WHERE is_hidden = 1
     ")

  l. Unread notifications backlog:
     run_select_query(sql="
       SELECT type, COUNT(*) AS unread_count
       FROM notifications
       WHERE is_read = 0
       GROUP BY type
       ORDER BY unread_count DESC
     ")

STEP 5 — REPORT

  ## Platform Activity Summary — Last {period_days} Days

  ### Content
  - Posts published: N  (daily average: N/{period_days})
  - Top category: <name> with N posts
  - Top tag: <name> used in N posts
  - Post status breakdown: N published / N draft / N archived

  ### Engagement
  - Comments: N total in period, top post: "<title>" with N comments
  - Likes: N on posts, N on comments
  - New follows: N

  ### Community Health
  - Most-followed profiles: ranked list with follower counts
  - Hidden comments: N (moderation load indicator)
  - Unread notification backlog: breakdown by type

  ### Trends (daily chart)
  Show a simple text-based daily chart for posts and comments if data allows.
  Example:
    May 01 ▓▓▓░░ 3 posts, 12 comments
    May 02 ▓░░░░ 1 post,   4 comments

  ### Key Insights
  Three to five bullet-point insights drawn directly from the data
  (e.g. "Tutorial posts receive 3× more comments than opinion posts").

  ### Suggested Actions
  Two or three product or content recommendations based on the data.

IMPORTANT RULES:
  • Query only the tables confirmed accessible in Step 1.
  • Never query users, audit_logs, api_keys, oauth_accounts, or
    password_reset_tokens — they are excluded.
  • user_profiles is accessible and contains public info (full_name, bio,
    location, avatar_url) — this is safe to use.
  • Use DATE_SUB(NOW(), INTERVAL {period_days} DAY) consistently for the time window.
  • If a table does not exist or is empty, skip its section and note it.
