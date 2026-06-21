CREATE TABLE IF NOT EXISTS guild_settings (
    guild_id        BIGINT UNSIGNED PRIMARY KEY,
    blacklist_user_enabled   BOOLEAN NOT NULL DEFAULT TRUE,
    blacklist_server_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    log_channel_id BIGINT UNSIGNED NULL,
    bot_nickname    VARCHAR(32) NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blacklisted_users (
    user_id     BIGINT UNSIGNED PRIMARY KEY,
    reason      VARCHAR(512) NOT NULL,
    reported_by BIGINT UNSIGNED NOT NULL,
    added_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blacklisted_servers (
    guild_id    BIGINT UNSIGNED PRIMARY KEY,
    reason      VARCHAR(512) NOT NULL,
    reported_by BIGINT UNSIGNED NOT NULL,
    added_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blacklist_reports (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    target_type ENUM('user', 'server') NOT NULL,
    target_id   BIGINT UNSIGNED NOT NULL,
    reason      VARCHAR(1024) NOT NULL,
    reported_by BIGINT UNSIGNED NOT NULL,
    status      ENUM('pending', 'accepted', 'rejected') NOT NULL DEFAULT 'pending',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS whitelist (
    guild_id    BIGINT UNSIGNED NOT NULL,
    entity_type ENUM('user', 'server') NOT NULL,
    entity_id   BIGINT UNSIGNED NOT NULL,
    added_by    BIGINT UNSIGNED NOT NULL,
    added_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, entity_type, entity_id)
);

CREATE TABLE IF NOT EXISTS bot_plus (
    guild_id    BIGINT UNSIGNED PRIMARY KEY,
    granted_by  BIGINT UNSIGNED NOT NULL,
    granted_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at  DATETIME NULL
);

CREATE TABLE IF NOT EXISTS ticket_panels (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id    BIGINT UNSIGNED NOT NULL,
    channel_id  BIGINT UNSIGNED NOT NULL,
    message_id  BIGINT UNSIGNED NULL,
    title       VARCHAR(256) NOT NULL,
    description VARCHAR(2048) NOT NULL,
    color       INT UNSIGNED NOT NULL,
    button_label   VARCHAR(80) NOT NULL DEFAULT 'Open Ticket',
    category_id    BIGINT UNSIGNED NULL,
    support_role_id BIGINT UNSIGNED NULL,
    welcome_message VARCHAR(1000) NULL,
    created_by  BIGINT UNSIGNED NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- For databases created before welcome_message existed (MySQL 8.0.29+/MariaDB 10.6+):
ALTER TABLE ticket_panels ADD COLUMN IF NOT EXISTS welcome_message VARCHAR(1000) NULL;

CREATE TABLE IF NOT EXISTS giveaways (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id        BIGINT UNSIGNED NOT NULL,
    channel_id      BIGINT UNSIGNED NOT NULL,
    message_id      BIGINT UNSIGNED NULL,
    host_id         BIGINT UNSIGNED NOT NULL,
    prize           VARCHAR(256) NOT NULL,
    winner_count    INT UNSIGNED NOT NULL DEFAULT 1,
    required_role_id BIGINT UNSIGNED NULL,
    ends_at         DATETIME NOT NULL,
    ended           BOOLEAN NOT NULL DEFAULT FALSE,
    color           INT UNSIGNED NULL,
    image_url       VARCHAR(512) NULL,
    thumbnail_url   VARCHAR(512) NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- For databases created before color/image_url/thumbnail_url existed (MySQL 8.0.29+/MariaDB 10.6+):
ALTER TABLE giveaways ADD COLUMN IF NOT EXISTS color INT UNSIGNED NULL;
ALTER TABLE giveaways ADD COLUMN IF NOT EXISTS image_url VARCHAR(512) NULL;
ALTER TABLE giveaways ADD COLUMN IF NOT EXISTS thumbnail_url VARCHAR(512) NULL;

CREATE TABLE IF NOT EXISTS giveaway_entries (
    giveaway_id INT UNSIGNED NOT NULL,
    user_id     BIGINT UNSIGNED NOT NULL,
    entered_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (giveaway_id, user_id)
);

CREATE TABLE IF NOT EXISTS giveaway_bonus_roles (
    giveaway_id   INT UNSIGNED NOT NULL,
    role_id       BIGINT UNSIGNED NOT NULL,
    bonus_entries INT UNSIGNED NOT NULL,
    PRIMARY KEY (giveaway_id, role_id)
);

CREATE TABLE IF NOT EXISTS giveaway_templates (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id        BIGINT UNSIGNED NOT NULL,
    name            VARCHAR(100) NOT NULL,
    prize           VARCHAR(256) NOT NULL,
    winner_count    INT UNSIGNED NOT NULL DEFAULT 1,
    required_role_id BIGINT UNSIGNED NULL,
    color           INT UNSIGNED NULL,
    image_url       VARCHAR(512) NULL,
    thumbnail_url   VARCHAR(512) NULL,
    created_by      BIGINT UNSIGNED NOT NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_guild_template (guild_id, name)
);

CREATE TABLE IF NOT EXISTS starboard_settings (
    guild_id    BIGINT UNSIGNED PRIMARY KEY,
    channel_id  BIGINT UNSIGNED NOT NULL,
    emoji       VARCHAR(64) NOT NULL DEFAULT '⭐',
    threshold   INT UNSIGNED NOT NULL DEFAULT 3,
    enabled     BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS starboard_posts (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id            BIGINT UNSIGNED NOT NULL,
    source_message_id   BIGINT UNSIGNED NOT NULL UNIQUE,
    source_channel_id   BIGINT UNSIGNED NOT NULL,
    starboard_message_id BIGINT UNSIGNED NOT NULL,
    star_count          INT UNSIGNED NOT NULL DEFAULT 0,
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mod_cases (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id        BIGINT UNSIGNED NOT NULL,
    user_id         BIGINT UNSIGNED NOT NULL,
    moderator_id    BIGINT UNSIGNED NOT NULL,
    action          ENUM('warn', 'kick', 'ban', 'unban', 'timeout', 'untimeout', 'purge') NOT NULL,
    reason          VARCHAR(1024) NOT NULL,
    duration_seconds INT UNSIGNED NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS automod_settings (
    guild_id            BIGINT UNSIGNED PRIMARY KEY,
    enabled             BOOLEAN NOT NULL DEFAULT FALSE,
    use_default_list    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS automod_words (
    guild_id    BIGINT UNSIGNED NOT NULL,
    word        VARCHAR(64) NOT NULL,
    added_by    BIGINT UNSIGNED NOT NULL,
    added_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, word)
);

CREATE TABLE IF NOT EXISTS applications (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id        BIGINT UNSIGNED NOT NULL,
    name            VARCHAR(100) NOT NULL,
    review_channel_id BIGINT UNSIGNED NOT NULL,
    grant_role_id   BIGINT UNSIGNED NULL,
    enabled         BOOLEAN NOT NULL DEFAULT TRUE,
    panel_channel_id BIGINT UNSIGNED NULL,
    panel_message_id BIGINT UNSIGNED NULL,
    created_by      BIGINT UNSIGNED NOT NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_guild_name (guild_id, name)
);

-- For databases created before panel_channel_id/panel_message_id existed (MySQL 8.0.29+/MariaDB 10.6+):
ALTER TABLE applications ADD COLUMN IF NOT EXISTS panel_channel_id BIGINT UNSIGNED NULL;
ALTER TABLE applications ADD COLUMN IF NOT EXISTS panel_message_id BIGINT UNSIGNED NULL;

CREATE TABLE IF NOT EXISTS application_questions (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    application_id  INT UNSIGNED NOT NULL,
    position        TINYINT UNSIGNED NOT NULL,
    question        VARCHAR(300) NOT NULL
);

CREATE TABLE IF NOT EXISTS application_submissions (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    application_id  INT UNSIGNED NOT NULL,
    guild_id        BIGINT UNSIGNED NOT NULL,
    user_id         BIGINT UNSIGNED NOT NULL,
    answers         JSON NOT NULL,
    status          ENUM('pending', 'accepted', 'denied') NOT NULL DEFAULT 'pending',
    message_id      BIGINT UNSIGNED NULL,
    channel_id      BIGINT UNSIGNED NULL,
    reviewed_by     BIGINT UNSIGNED NULL,
    reviewed_at     DATETIME NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staff_roles (
    guild_id    BIGINT UNSIGNED NOT NULL,
    role_id     BIGINT UNSIGNED NOT NULL,
    added_by    BIGINT UNSIGNED NOT NULL,
    added_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, role_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    guild_id    BIGINT UNSIGNED NOT NULL,
    panel_id    INT UNSIGNED NOT NULL,
    channel_id  BIGINT UNSIGNED NOT NULL,
    message_id  BIGINT UNSIGNED NULL,
    opener_id   BIGINT UNSIGNED NOT NULL,
    claimed_by  BIGINT UNSIGNED NULL,
    status      ENUM('open', 'closed') NOT NULL DEFAULT 'open',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at   DATETIME NULL,
    closed_by   BIGINT UNSIGNED NULL
);

-- For databases created before message_id/claimed_by existed (MySQL 8.0.29+/MariaDB 10.6+):
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS message_id BIGINT UNSIGNED NULL;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS claimed_by BIGINT UNSIGNED NULL;
