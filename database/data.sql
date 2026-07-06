-- ============================================================
-- Database MCP Server — Sample Seed Data
-- ============================================================
-- Import AFTER table.sql:
--   mysql -u root -p your_database < database/data.sql
-- ============================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ------------------------------------------------------------
-- roles
-- ------------------------------------------------------------
INSERT INTO `roles` (`id`, `name`, `description`) VALUES
  (1, 'admin',     'Full platform access including user management and settings'),
  (2, 'member',    'Standard registered user with post, comment, and like access'),
  (3, 'moderator', 'Can hide comments, archive posts, and manage reported content'),
  (4, 'viewer',    'Read-only access; cannot post or comment');

-- ------------------------------------------------------------
-- permissions
-- ------------------------------------------------------------
INSERT INTO `permissions` (`id`, `name`, `description`) VALUES
  (1,  'posts.create',         'Create new posts'),
  (2,  'posts.edit_own',       'Edit own posts'),
  (3,  'posts.edit_any',       'Edit any post'),
  (4,  'posts.delete_own',     'Delete own posts'),
  (5,  'posts.delete_any',     'Delete any post'),
  (6,  'comments.create',      'Create comments'),
  (7,  'comments.edit_own',    'Edit own comments'),
  (8,  'comments.hide_any',    'Hide any comment'),
  (9,  'users.view_list',      'View user list'),
  (10, 'users.manage',         'Create, update, deactivate users'),
  (11, 'roles.assign',         'Assign roles to users'),
  (12, 'api_keys.manage_own',  'Create and revoke own API keys'),
  (13, 'audit_logs.view',      'View audit log entries'),
  (14, 'notifications.manage', 'Send platform-wide notifications');

-- ------------------------------------------------------------
-- role_permissions
-- ------------------------------------------------------------
-- admin gets everything
INSERT INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (1,1),(1,2),(1,3),(1,4),(1,5),(1,6),(1,7),(1,8),
  (1,9),(1,10),(1,11),(1,12),(1,13),(1,14);

-- member
INSERT INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (2,1),(2,2),(2,4),(2,6),(2,7),(2,12);

-- moderator
INSERT INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (3,3),(3,5),(3,6),(3,7),(3,8),(3,9),(3,13);

-- viewer
INSERT INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (4,9);

-- ------------------------------------------------------------
-- users  (passwords are bcrypt hashes of 'Password@123')
-- ------------------------------------------------------------
INSERT INTO `users` (`id`,`username`,`email`,`password_hash`,`role_id`,`is_active`,`is_email_verified`,`last_login_at`,`created_at`) VALUES
  (1,  'alice_admin',   'alice@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 1, 1, 1, '2026-05-05 09:15:00', '2025-01-10 08:00:00'),
  (2,  'bob_dev',       'bob@example.com',      '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-05 11:30:00', '2025-02-14 10:20:00'),
  (3,  'carol_mod',     'carol@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 3, 1, 1, '2026-05-04 16:45:00', '2025-03-01 12:00:00'),
  (4,  'dan_member',    'dan@example.com',      '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-03 08:00:00', '2025-03-15 09:30:00'),
  (5,  'eve_writer',    'eve@example.com',      '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-04 14:20:00', '2025-04-02 11:15:00'),
  (6,  'frank_view',    'frank@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 4, 1, 0, NULL,                  '2025-04-10 07:45:00'),
  (7,  'grace_dev',     'grace@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-01 10:00:00', '2025-04-20 13:00:00'),
  (8,  'henry_ops',     'henry@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-04-28 09:30:00', '2025-05-05 15:20:00'),
  (9,  'isla_design',   'isla@example.com',     '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-02 08:15:00', '2025-05-18 11:00:00'),
  (10, 'jack_analyst',  'jack@example.com',     '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 0, 1, '2026-03-10 12:00:00', '2025-06-01 09:00:00'),
  (11, 'karen_pm',      'karen@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-05 07:55:00', '2025-06-15 10:30:00'),
  (12, 'liam_sre',      'liam@example.com',     '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-04 22:10:00', '2025-07-01 08:45:00'),
  (13, 'mia_frontend',  'mia@example.com',      '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-03 18:30:00', '2025-07-20 14:00:00'),
  (14, 'noah_backend',  'noah@example.com',     '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-05 06:00:00', '2025-08-05 09:15:00'),
  (15, 'olivia_qa',     'olivia@example.com',   '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 0, NULL,                  '2025-08-22 11:45:00'),
  (16, 'peter_infra',   'peter@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-04-30 20:00:00', '2025-09-10 10:00:00'),
  (17, 'quinn_sec',     'quinn@example.com',    '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 3, 1, 1, '2026-05-05 13:45:00', '2025-09-25 08:00:00'),
  (18, 'rachel_data',   'rachel@example.com',   '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-04 11:00:00', '2025-10-08 09:30:00'),
  (19, 'sam_mobile',    'sam@example.com',      '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-02 15:20:00', '2025-10-20 12:00:00'),
  (20, 'tina_growth',   'tina@example.com',     '$2b$12$KIX/sNkOSFNtLjF4SdRmPeQ9aDy6tnO8JXb1rVkHm4WzYq7uS2aKC', 2, 1, 1, '2026-05-05 10:30:00', '2025-11-01 08:00:00');

-- ------------------------------------------------------------
-- user_profiles
-- ------------------------------------------------------------
INSERT INTO `user_profiles` (`user_id`,`full_name`,`bio`,`avatar_url`,`website_url`,`location`,`github_url`,`twitter_url`) VALUES
  (1,  'Alice Admin',      'Platform administrator. Keeping the lights on.',          'https://avatars.example.com/alice.jpg',   'https://alice.dev',     'San Francisco, CA', 'https://github.com/alice-admin',   NULL),
  (2,  'Bob Developer',    'Full-stack engineer. Open source enthusiast.',            'https://avatars.example.com/bob.jpg',     'https://bobdev.io',     'New York, NY',      'https://github.com/bob-dev',       'https://twitter.com/bob_dev'),
  (3,  'Carol Moderator',  'Community moderator. Keeping discussions healthy.',       'https://avatars.example.com/carol.jpg',   NULL,                    'Austin, TX',        NULL,                               'https://twitter.com/carol_mod'),
  (4,  'Dan Member',       'Backend developer interested in distributed systems.',   'https://avatars.example.com/dan.jpg',     NULL,                    'Seattle, WA',       'https://github.com/dan-member',    NULL),
  (5,  'Eve Writer',       'Technical writer and developer advocate.',               'https://avatars.example.com/eve.jpg',     'https://eveblogs.com',  'London, UK',        NULL,                               'https://twitter.com/eve_writes'),
  (6,  'Frank Viewer',     'Just here to read great content.',                       NULL,                                      NULL,                    'Chicago, IL',       NULL,                               NULL),
  (7,  'Grace Developer',  'Cloud-native developer. Kubernetes certified.',           'https://avatars.example.com/grace.jpg',   'https://gracek8s.dev',  'Portland, OR',      'https://github.com/grace-dev',     NULL),
  (8,  'Henry Ops',        'DevOps engineer. Infrastructure as code advocate.',      'https://avatars.example.com/henry.jpg',   NULL,                    'Denver, CO',        'https://github.com/henry-ops',     'https://twitter.com/henry_ops'),
  (9,  'Isla Design',      'UI/UX designer who codes. Design systems nerd.',         'https://avatars.example.com/isla.jpg',    'https://isladesign.co', 'Berlin, Germany',   NULL,                               'https://twitter.com/isla_design'),
  (10, 'Jack Analyst',     'Data analyst. Python and SQL all day.',                  'https://avatars.example.com/jack.jpg',    NULL,                    'Boston, MA',        'https://github.com/jack-analyst',  NULL),
  (11, 'Karen PM',         'Product manager focused on developer tools.',            'https://avatars.example.com/karen.jpg',   NULL,                    'Toronto, Canada',   NULL,                               'https://twitter.com/karen_pm'),
  (12, 'Liam SRE',         'SRE with a passion for observability and reliability.',  'https://avatars.example.com/liam.jpg',    NULL,                    'Dublin, Ireland',   'https://github.com/liam-sre',      NULL),
  (13, 'Mia Frontend',     'React and TypeScript developer. CSS wizard.',            'https://avatars.example.com/mia.jpg',     'https://mia.codes',     'Amsterdam, NL',     'https://github.com/mia-frontend',  'https://twitter.com/mia_codes'),
  (14, 'Noah Backend',     'Go and Python developer. API design enthusiast.',        'https://avatars.example.com/noah.jpg',    NULL,                    'Singapore',         'https://github.com/noah-backend',  NULL),
  (15, 'Olivia QA',        'Quality engineer. Automation testing specialist.',       NULL,                                      NULL,                    'Sydney, Australia', NULL,                               NULL),
  (16, 'Peter Infra',      'Infrastructure engineer. Terraform and AWS.',            'https://avatars.example.com/peter.jpg',   NULL,                    'Vancouver, Canada', 'https://github.com/peter-infra',   NULL),
  (17, 'Quinn Security',   'Application security engineer. OWASP contributor.',     'https://avatars.example.com/quinn.jpg',   NULL,                    'Washington, DC',    'https://github.com/quinn-sec',     'https://twitter.com/quinn_sec'),
  (18, 'Rachel Data',      'Data engineer. Pipelines and warehouses.',               'https://avatars.example.com/rachel.jpg',  NULL,                    'Chicago, IL',       'https://github.com/rachel-data',   NULL),
  (19, 'Sam Mobile',       'iOS and Android developer. Flutter enthusiast.',         'https://avatars.example.com/sam.jpg',     NULL,                    'Miami, FL',         'https://github.com/sam-mobile',    'https://twitter.com/sam_mobile'),
  (20, 'Tina Growth',      'Growth hacker and analytics engineer.',                 'https://avatars.example.com/tina.jpg',    'https://tinagrowth.io', 'Los Angeles, CA',   NULL,                               'https://twitter.com/tina_growth');

-- ------------------------------------------------------------
-- user_roles
-- ------------------------------------------------------------
INSERT INTO `user_roles` (`user_id`,`role_id`,`granted_by`) VALUES
  (1,1,NULL),(2,2,1),(3,3,1),(4,2,1),(5,2,1),(6,4,1),(7,2,1),(8,2,1),
  (9,2,1),(10,2,1),(11,2,1),(12,2,1),(13,2,1),(14,2,1),(15,2,1),
  (16,2,1),(17,3,1),(18,2,1),(19,2,1),(20,2,1);

-- ------------------------------------------------------------
-- oauth_accounts
-- ------------------------------------------------------------
INSERT INTO `oauth_accounts` (`user_id`,`provider`,`provider_user_id`,`token_expires_at`) VALUES
  (2,  'github',  'gh_112233',   '2026-06-01 00:00:00'),
  (4,  'github',  'gh_445566',   '2026-06-01 00:00:00'),
  (5,  'google',  'g_778899aab', '2026-05-20 00:00:00'),
  (7,  'github',  'gh_001122',   '2026-06-15 00:00:00'),
  (9,  'google',  'g_334455ccd', '2026-05-25 00:00:00'),
  (13, 'github',  'gh_667788',   '2026-07-01 00:00:00'),
  (14, 'google',  'g_990011eef', '2026-06-10 00:00:00'),
  (19, 'apple',   'ap_123abc',   '2026-08-01 00:00:00');

-- ------------------------------------------------------------
-- password_reset_tokens
-- ------------------------------------------------------------
INSERT INTO `password_reset_tokens` (`user_id`,`token_hash`,`expires_at`,`used_at`) VALUES
  (6,  'sha256_token_frank_01',   '2026-05-06 10:00:00', NULL),
  (10, 'sha256_token_jack_02',    '2025-12-01 10:00:00', '2025-11-30 15:30:00'),
  (15, 'sha256_token_olivia_03',  '2026-05-07 08:00:00', NULL);

-- ------------------------------------------------------------
-- api_keys
-- ------------------------------------------------------------
INSERT INTO `api_keys` (`user_id`,`name`,`key_hash`,`key_prefix`,`scopes`,`last_used_at`,`expires_at`,`is_active`) VALUES
  (1,  'Admin CLI Key',        'hash_ak_admin_001',   'mcp_adm_001', 'read,write,admin', '2026-05-05 09:00:00', NULL,                  1),
  (2,  'Personal Dev Key',     'hash_ak_bob_001',     'mcp_bob_001', 'read',             '2026-05-04 18:00:00', '2027-01-01 00:00:00', 1),
  (7,  'CI Pipeline Key',      'hash_ak_grace_001',   'mcp_grc_001', 'read',             '2026-05-05 02:00:00', NULL,                  1),
  (12, 'Monitoring Key',       'hash_ak_liam_001',    'mcp_lm_001',  'read',             '2026-05-05 12:00:00', NULL,                  1),
  (14, 'API Integration Key',  'hash_ak_noah_001',    'mcp_noh_001', 'read',             '2026-04-20 09:00:00', '2026-12-31 00:00:00', 1),
  (18, 'Data Pipeline Key',    'hash_ak_rachel_001',  'mcp_rch_001', 'read',             '2026-05-03 06:00:00', NULL,                  1),
  (2,  'Old Dev Key (revoked)','hash_ak_bob_000',     'mcp_bob_000', 'read',             '2025-09-01 10:00:00', NULL,                  0);

-- ------------------------------------------------------------
-- categories
-- ------------------------------------------------------------
INSERT INTO `categories` (`id`,`name`,`slug`,`description`,`parent_id`,`sort_order`) VALUES
  (1,  'Engineering',        'engineering',          'Software engineering articles and tutorials',        NULL, 1),
  (2,  'Backend',            'backend',              'Server-side development, APIs, and databases',       1,    1),
  (3,  'Frontend',           'frontend',             'UI development, React, CSS, and design systems',    1,    2),
  (4,  'DevOps & SRE',       'devops-sre',           'Infrastructure, CI/CD, and reliability engineering', 1,   3),
  (5,  'Security',           'security',             'Application and infrastructure security',            1,    4),
  (6,  'Data & AI',          'data-ai',              'Data engineering, ML, and AI applications',          1,    5),
  (7,  'Career & Growth',    'career-growth',        'Tips on career development in tech',                NULL, 2),
  (8,  'Open Source',        'open-source',          'Open source projects, contributions, and news',     NULL, 3),
  (9,  'Product',            'product',              'Product management, roadmaps, and strategy',        NULL, 4),
  (10, 'Community',          'community',            'Platform news, events, and discussions',            NULL, 5);

-- ------------------------------------------------------------
-- tags
-- ------------------------------------------------------------
INSERT INTO `tags` (`id`,`name`,`slug`) VALUES
  (1,  'Python',        'python'),
  (2,  'Go',            'go'),
  (3,  'TypeScript',    'typescript'),
  (4,  'React',         'react'),
  (5,  'Kubernetes',    'kubernetes'),
  (6,  'Docker',        'docker'),
  (7,  'PostgreSQL',    'postgresql'),
  (8,  'MySQL',         'mysql'),
  (9,  'Redis',         'redis'),
  (10, 'API Design',    'api-design'),
  (11, 'Security',      'security'),
  (12, 'Testing',       'testing'),
  (13, 'CI/CD',         'ci-cd'),
  (14, 'MCP',           'mcp'),
  (15, 'AI Agents',     'ai-agents'),
  (16, 'Performance',   'performance'),
  (17, 'Open Source',   'open-source'),
  (18, 'Career',        'career'),
  (19, 'System Design', 'system-design'),
  (20, 'Observability', 'observability');

-- ------------------------------------------------------------
-- posts
-- ------------------------------------------------------------
INSERT INTO `posts` (`id`,`user_id`,`category_id`,`title`,`slug`,`body`,`excerpt`,`status`,`view_count`,`published_at`,`created_at`) VALUES
  (1,  2,  2,  'Building a Read-Only MySQL MCP Server with FastMCP',
              'building-read-only-mysql-mcp-server-fastmcp',
              'In this post we walk through how to build a secure, read-only MySQL MCP server using FastMCP and Python 3.13. We cover environment configuration, query validation, token blocklists, and rate limiting to protect your production database while giving AI assistants safe read access.\n\nThe key insight is layering defences: application-level query validation, a MySQL user with SELECT-only grants, table exclusion lists, and per-tool rate limiting all work together.',
              'How to expose your MySQL database to AI assistants safely using FastMCP and a layered security model.',
              'published', 3820, '2026-01-15 10:00:00', '2026-01-14 18:00:00'),

  (2,  5,  3,  'Design Systems in 2026: What Actually Works',
              'design-systems-2026-what-actually-works',
              'Design systems promise consistency and speed, but most teams struggle with adoption. After working on three design systems at different company sizes, here is what I have learned about what makes them succeed or fail.\n\nThe most important factor is not the component library — it is the feedback loop between designers and engineers. Without a clear process for proposing, debating, and shipping changes, even the best-documented systems go stale.',
              'Lessons learned from building design systems at small, medium, and large companies.',
              'published', 2140, '2026-02-03 09:00:00', '2026-02-02 20:00:00'),

  (3,  7,  4,  'Zero-Downtime Deployments with Kubernetes and Argo Rollouts',
              'zero-downtime-deployments-kubernetes-argo-rollouts',
              'Rolling updates are fine until they are not. When your deployment touches a database schema or a breaking API change, you need a more sophisticated strategy. In this post we explore blue-green and canary deployments using Argo Rollouts, and how to automate rollback using Prometheus metrics as the signal.',
              'How to deploy safely with canary and blue-green strategies using Argo Rollouts.',
              'published', 4510, '2026-02-20 11:00:00', '2026-02-19 14:00:00'),

  (4,  14, 2,  'Designing Idempotent APIs: Patterns and Anti-Patterns',
              'designing-idempotent-apis-patterns-anti-patterns',
              'Idempotency is one of those concepts that sounds simple but hides a lot of nuance. This post covers the patterns that work (idempotency keys, conditional requests, event deduplication) and the anti-patterns that look correct but fail under concurrent load.',
              'Practical patterns for building APIs that are safe to retry.',
              'published', 1870, '2026-03-01 10:00:00', '2026-02-28 16:00:00'),

  (5,  17, 5,  'OWASP Top 10 for API Developers in 2026',
              'owasp-top-10-api-developers-2026',
              'The OWASP API Security Top 10 was updated this year. This post walks through each risk with real code examples and concrete mitigations. Special attention to Broken Object Property Level Authorization (BOPLA) — the vulnerability hiding in almost every GraphQL and REST API.',
              'Updated OWASP API security risks with code examples and fixes.',
              'published', 5230, '2026-03-15 09:00:00', '2026-03-14 12:00:00'),

  (6,  18, 6,  'Building Real-Time Data Pipelines with Kafka and dbt',
              'building-real-time-data-pipelines-kafka-dbt',
              'Combining Kafka for streaming ingestion with dbt for transformation gives you a powerful real-time analytics stack. This post shows the architecture we use at scale: Kafka → Flink → Iceberg → dbt → analytics DB. We cover exactly-once semantics, schema evolution, and monitoring.',
              'Architecture for real-time streaming pipelines combining Kafka, Flink, and dbt.',
              'published', 2900, '2026-03-28 10:00:00', '2026-03-27 18:00:00'),

  (7,  13, 3,  'React Server Components in Production: Six Months Later',
              'react-server-components-production-six-months',
              'We migrated a large customer-facing app to React Server Components six months ago. Here is an honest retrospective: what improved (initial load time, data fetching simplicity), what got harder (testing, debugging, mental model), and what we would do differently.',
              'An honest retrospective on migrating to React Server Components at scale.',
              'published', 3390, '2026-04-05 11:00:00', '2026-04-04 20:00:00'),

  (8,  8,  4,  'OpenTelemetry in Go: From Zero to Production',
              'opentelemetry-go-zero-to-production',
              'OpenTelemetry finally has first-class Go support. This walkthrough takes a bare Go HTTP service and adds distributed tracing, metrics, and logs using the OTel SDK, exporting to both Grafana Tempo and Prometheus. Includes a docker-compose environment you can run locally.',
              'Complete walkthrough for adding OpenTelemetry observability to a Go service.',
              'published', 4120, '2026-04-18 10:00:00', '2026-04-17 15:00:00'),

  (9,  11, 9,  'Writing PRDs That Engineers Actually Read',
              'writing-prds-engineers-actually-read',
              'Most PRDs are too long, too vague, or both. After years of writing specs that gathered dust, I developed a format that works: one-page context, explicit non-goals, decision log, and open questions. This post shares the template and the reasoning behind each section.',
              'A practical PRD template that balances clarity and brevity.',
              'published', 1640, '2026-04-25 09:00:00', '2026-04-24 17:00:00'),

  (10, 4,  2,  'PostgreSQL Connection Pooling: PgBouncer vs pgpool-II vs Supavisor',
              'postgresql-connection-pooling-comparison-2026',
              'Connection pooling is critical at scale but the options are confusing. This post benchmarks PgBouncer transaction mode, pgpool-II, and Supabase Supavisor under realistic load patterns, measuring latency, throughput, and behaviour during failover.',
              'Benchmarking and comparing PostgreSQL connection poolers in 2026.',
              'published', 2750, '2026-05-01 10:00:00', '2026-04-30 14:00:00'),

  (11, 2,  8,  'How I Contribute to Open Source While Working Full-Time',
              'contributing-open-source-full-time-job',
              'Finding time for open source when you have a full-time job is hard. This post shares the strategies that work for me: narrow scope contributions, documentation PRs as a warm-up, using issues as a learning queue, and setting sustainable limits.',
              'Practical strategies for consistent open source contribution around a full-time job.',
              'published', 1180, '2026-05-03 09:00:00', '2026-05-02 19:00:00'),

  (12, 20, 7,  'From IC to Manager: What I Wish Someone Had Told Me',
              'ic-to-engineering-manager-lessons',
              'The transition from individual contributor to manager is one of the hardest career shifts in tech. Your identity, your metrics of success, and your daily schedule all change at once. This post covers the first 90 days: what to prioritize, what to stop doing, and how to handle the loneliness.',
              'Honest lessons from making the IC-to-manager transition.',
              'draft', 0, NULL, '2026-05-05 16:00:00'),

  (13, 9,  3,  'Accessible Color Palettes: The Math Behind Good Contrast',
              'accessible-color-palettes-math-contrast',
              'WCAG contrast ratios sound simple but building a full accessible palette that also looks good is surprisingly hard. This post covers the perceptual lightness model, how to use the APCA algorithm, and the tooling we use to generate and validate our design system tokens.',
              'How to build WCAG-compliant color palettes that look great.',
              'published', 2060, '2026-05-04 10:00:00', '2026-05-03 21:00:00');

-- ------------------------------------------------------------
-- post_tags
-- ------------------------------------------------------------
INSERT INTO `post_tags` (`post_id`,`tag_id`) VALUES
  (1,8),(1,14),(1,15),(1,1),
  (2,4),(2,3),
  (3,5),(3,6),(3,13),(3,20),
  (4,10),(4,2),(4,19),
  (5,11),(5,10),
  (6,7),(6,9),(6,16),
  (7,4),(7,3),(7,16),
  (8,2),(8,20),(8,6),
  (9,18),
  (10,7),(10,16),(10,19),
  (11,17),(11,18),
  (12,18),
  (13,3),(13,4);

-- ------------------------------------------------------------
-- comments
-- ------------------------------------------------------------
INSERT INTO `comments` (`id`,`post_id`,`user_id`,`parent_id`,`body`,`created_at`) VALUES
  (1,  1, 4,  NULL, 'Great write-up! The section on token blocklists is exactly what I needed. One question — do you validate the query after stripping comments, or before?', '2026-01-15 11:30:00'),
  (2,  1, 2,  1,    'After! The normalize_query function strips comments first, then the token check runs on the clean string. That way you cannot smuggle a blocked keyword inside a comment.', '2026-01-15 12:00:00'),
  (3,  1, 7,  NULL, 'Excellent post. We use a similar approach but with an ORM allowlist instead of a raw token blocklist. Curious whether you considered that approach.', '2026-01-15 14:20:00'),
  (4,  1, 2,  3,    'Yes, ORM allowlist was the first design but it made the tool less useful for ad-hoc analysis queries. The token blocklist + prefix allowlist felt like the right tradeoff.', '2026-01-15 15:00:00'),
  (5,  2, 13, NULL, 'This resonates deeply. The feedback loop point is under-discussed. Ours broke down because designers and engineers were in different tools.', '2026-02-03 10:15:00'),
  (6,  2, 9,  5,    'Same experience here. We solved it by embedding a design token PR process inside our regular sprint. Reduced the "this component is stale" complaints by a lot.', '2026-02-03 11:00:00'),
  (7,  3, 8,  NULL, 'Argo Rollouts is underrated. The analysis run feature — where it automatically rolls back on a Prometheus alert — saved us twice this quarter.', '2026-02-20 13:00:00'),
  (8,  3, 12, NULL, 'How do you handle database migrations in this setup? Schema changes feel like the hardest part of zero-downtime deploys.', '2026-02-20 14:30:00'),
  (9,  3, 7,  8,    'We run migrations separately as a pre-deploy job and require them to be backward-compatible (additive only) for at least one release cycle. Breaking changes go through a deprecation process.', '2026-02-20 15:00:00'),
  (10, 5, 4,  NULL, 'The BOPLA section alone was worth the read. I audited our GraphQL API after reading this and found two places where we were leaking internal fields.', '2026-03-15 10:45:00'),
  (11, 5, 17, 10,   'Glad it was useful! BOPLA is so common in GraphQL because the resolver model makes it easy to accidentally expose fields from the ORM model directly.', '2026-03-15 11:30:00'),
  (12, 6, 18, NULL, 'Solid overview. One thing worth mentioning — Iceberg schema evolution is great but you still need to think carefully about partition spec changes. Those are not free.', '2026-03-28 12:00:00'),
  (13, 7, 13, NULL, 'Six months matches our experience closely. Testing is the biggest pain. We ended up with a wrapper that makes RSC unit-testable but it adds boilerplate.', '2026-04-05 13:00:00'),
  (14, 8, 12, NULL, 'The docker-compose setup is a huge time saver. I had our Go service instrumented and shipping to Tempo in about an hour.', '2026-04-18 12:00:00'),
  (15, 10, 2, NULL, 'Supavisor benchmark numbers are interesting. Did you test with prepared statements? My understanding is pgBouncer in transaction mode breaks named prepared statements.', '2026-05-01 11:30:00'),
  (16, 10, 4, 15,   'Yes that is correct and it is a real footgun. We note it in the conclusion — if you rely heavily on prepared statements you probably want pgpool or Supavisor.', '2026-05-01 12:00:00'),
  (17, 13, 9, NULL, 'The APCA section is fantastic. Most developers do not know the WCAG 2.x contrast formula has known issues for small text. Good to see APCA getting more coverage.', '2026-05-04 11:00:00');

-- ------------------------------------------------------------
-- likes
-- ------------------------------------------------------------
INSERT INTO `likes` (`user_id`,`target_type`,`target_id`) VALUES
  -- post likes
  (3,  'post', 1),(4,  'post', 1),(5,  'post', 1),(7,  'post', 1),(8,  'post', 1),
  (9,  'post', 1),(11, 'post', 1),(12, 'post', 1),(13, 'post', 1),(14, 'post', 1),
  (2,  'post', 3),(4,  'post', 3),(7,  'post', 3),(8,  'post', 3),(12, 'post', 3),
  (16, 'post', 3),(17, 'post', 3),(18, 'post', 3),
  (2,  'post', 5),(3,  'post', 5),(4,  'post', 5),(8,  'post', 5),(12, 'post', 5),
  (14, 'post', 5),(16, 'post', 5),(17, 'post', 5),(18, 'post', 5),(19, 'post', 5),
  (20, 'post', 5),
  (3,  'post', 7),(4,  'post', 7),(7,  'post', 7),(9,  'post', 7),(11, 'post', 7),
  (1,  'post', 8),(2,  'post', 8),(7,  'post', 8),(12, 'post', 8),(14, 'post', 8),
  (16, 'post', 8),
  (2,  'post', 10),(5,  'post', 10),(7,  'post', 10),(8,  'post', 10),(14, 'post', 10),
  -- comment likes
  (4,  'comment', 2),(7,  'comment', 2),(8,  'comment', 2),
  (2,  'comment', 9),(7,  'comment', 9),(12, 'comment', 9),
  (4,  'comment', 11),(14,'comment', 11),(19,'comment', 11);

-- ------------------------------------------------------------
-- followers
-- ------------------------------------------------------------
INSERT INTO `followers` (`follower_id`,`following_id`) VALUES
  (2,1),(3,1),(4,1),(5,1),(7,1),(8,1),(9,1),(12,1),(13,1),(14,1),(17,1),(18,1),(19,1),(20,1),
  (1,2),(3,2),(4,2),(5,2),(7,2),(9,2),(11,2),(13,2),(14,2),(16,2),
  (2,3),(4,3),(17,3),
  (2,4),(7,4),(8,4),(12,4),
  (2,5),(4,5),(9,5),(11,5),(13,5),(20,5),
  (2,7),(4,7),(8,7),(12,7),(14,7),(16,7),
  (2,8),(7,8),(12,8),(16,8),
  (2,9),(5,9),(13,9),
  (2,12),(7,12),(8,12),(16,12),
  (2,13),(5,13),(9,13),
  (2,14),(4,14),(7,14),(8,14),
  (2,17),(4,17),(8,17),(12,17),(14,17),
  (2,18),(7,18),(8,18),(16,18),
  (2,20),(5,20),(11,20),(13,20);

-- ------------------------------------------------------------
-- notifications
-- ------------------------------------------------------------
INSERT INTO `notifications` (`user_id`,`type`,`title`,`body`,`data`,`is_read`,`read_at`,`created_at`) VALUES
  (2,  'new_follower',   'Alice started following you',                  NULL,                                                         '{"follower_id":1}',              1, '2026-01-10 09:05:00', '2026-01-10 09:00:00'),
  (2,  'post_liked',     'Dan liked your post',                          'Dan liked "Building a Read-Only MySQL MCP Server"',           '{"post_id":1,"liker_id":4}',     1, '2026-01-15 12:10:00', '2026-01-15 12:05:00'),
  (2,  'new_comment',    'Grace commented on your post',                 'Grace left a comment on your MCP server post.',              '{"post_id":1,"comment_id":3}',   1, '2026-01-15 14:25:00', '2026-01-15 14:20:00'),
  (4,  'new_comment',    'Bob replied to your comment',                  'Bob replied to your comment on the MCP server post.',        '{"post_id":1,"comment_id":2}',   1, '2026-01-15 12:05:00', '2026-01-15 12:00:00'),
  (7,  'new_comment',    'Bob replied to your comment',                  'Bob replied about token blocklists vs ORM allowlists.',      '{"post_id":1,"comment_id":4}',   0, NULL,                  '2026-01-15 15:05:00'),
  (17, 'new_comment',    'Dan commented on your post',                   'Dan found a vulnerability in their GraphQL API after reading your post.', '{"post_id":5,"comment_id":10}', 1, '2026-03-15 11:00:00', '2026-03-15 10:50:00'),
  (17, 'post_liked',     '10 people liked your OWASP post',              'Your API security post is getting attention.',               '{"post_id":5,"count":10}',       0, NULL,                  '2026-03-16 08:00:00'),
  (8,  'new_comment',    'Liam commented on your post',                  'Liam found your docker-compose OTel setup useful.',          '{"post_id":8,"comment_id":14}',  0, NULL,                  '2026-04-18 12:05:00'),
  (4,  'new_comment',    'Bob replied to your comment',                  'Bob clarified the pgBouncer prepared statement limitation.',  '{"post_id":10,"comment_id":16}', 0, NULL,                  '2026-05-01 12:05:00'),
  (1,  'system',         'Welcome to the platform!',                     'Thanks for joining. Explore posts, follow interesting people, and share your knowledge.', NULL, 1, '2025-01-10 08:30:00', '2025-01-10 08:00:00'),
  (6,  'system',         'Verify your email',                            'Please verify your email address to unlock posting and commenting.', '{"email":"frank@example.com"}', 0, NULL, '2025-04-10 07:46:00'),
  (15, 'system',         'Verify your email',                            'Please verify your email address to unlock posting and commenting.', '{"email":"olivia@example.com"}', 0, NULL, '2025-08-22 11:46:00');

-- ------------------------------------------------------------
-- audit_logs
-- ------------------------------------------------------------
INSERT INTO `audit_logs` (`user_id`,`action`,`entity_type`,`entity_id`,`old_values`,`new_values`,`ip_address`,`user_agent`,`created_at`) VALUES
  (1,  'user.create',       'user',    2,  NULL,                                    '{"username":"bob_dev","email":"bob@example.com","role_id":2}',          '10.0.0.1',  'Claude Code/1.0',                    '2025-02-14 10:20:00'),
  (1,  'user.create',       'user',    3,  NULL,                                    '{"username":"carol_mod","role_id":3}',                                   '10.0.0.1',  'Claude Code/1.0',                    '2025-03-01 12:00:00'),
  (1,  'role.assign',       'user',    3,  '{"role_id":2}',                         '{"role_id":3}',                                                          '10.0.0.1',  'Mozilla/5.0 Chrome/124',             '2025-03-01 12:05:00'),
  (2,  'post.publish',      'post',    1,  '{"status":"draft"}',                    '{"status":"published","published_at":"2026-01-15T10:00:00"}',             '203.0.113.5','Mozilla/5.0 Chrome/124',           '2026-01-15 10:00:00'),
  (3,  'comment.hide',      'comment', 0,  '{"is_hidden":0}',                       '{"is_hidden":1}',                                                        '10.0.1.22', 'Mozilla/5.0 Firefox/123',            '2026-02-10 09:00:00'),
  (1,  'user.deactivate',   'user',    10, '{"is_active":1}',                       '{"is_active":0}',                                                        '10.0.0.1',  'Claude Code/1.0',                    '2026-03-10 12:05:00'),
  (2,  'api_key.create',    'api_key', 2,  NULL,                                    '{"name":"Personal Dev Key","scopes":"read"}',                             '203.0.113.5','Mozilla/5.0 Chrome/124',           '2026-01-16 09:00:00'),
  (2,  'api_key.revoke',    'api_key', 7,  '{"is_active":1}',                       '{"is_active":0}',                                                        '203.0.113.5','Mozilla/5.0 Chrome/124',           '2026-03-01 14:00:00'),
  (5,  'post.publish',      'post',    2,  '{"status":"draft"}',                    '{"status":"published","published_at":"2026-02-03T09:00:00"}',             '198.51.100.7','Mozilla/5.0 Safari/17',          '2026-02-03 09:00:00'),
  (17, 'post.publish',      'post',    5,  '{"status":"draft"}',                    '{"status":"published","published_at":"2026-03-15T09:00:00"}',             '10.0.2.55', 'Mozilla/5.0 Chrome/124',             '2026-03-15 09:00:00'),
  (1,  'settings.update',   'platform',NULL,'{"rate_limit_max_calls":100}',         '{"rate_limit_max_calls":60}',                                            '10.0.0.1',  'Claude Code/1.0',                    '2026-04-01 08:00:00'),
  (17, 'user.warn',         'user',    6,  NULL,                                    '{"reason":"Repeated spam comments","warned_by":17}',                     '10.0.1.22', 'Mozilla/5.0 Firefox/123',            '2026-04-15 10:30:00');

SET FOREIGN_KEY_CHECKS = 1;
