CREATE DATABASE IF NOT EXISTS kuaisar_analysis CHARACTER SET utf8mb4;
USE kuaisar_analysis;

CREATE TABLE IF NOT EXISTS rec_events (
    event_id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    item_id BIGINT,
    event_time DATETIME,
    event_date DATE NOT NULL,
    playing_time DOUBLE,
    duration_ms DOUBLE,
    click DOUBLE,
    like_flag TINYINT,
    search_flag TINYINT,
    search_item_related TINYINT,
    valid_play TINYINT,
    valid_duration TINYINT,
    complete_proxy TINYINT,
    INDEX (event_date, user_id),
    INDEX (user_id, event_date)
);
CREATE TABLE IF NOT EXISTS search_results (
    result_id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    session_id BIGINT NOT NULL,
    session_time DATETIME,
    event_date DATE NOT NULL,
    search_source VARCHAR(128),
    item_id BIGINT,
    item_type VARCHAR(128),
    click_cnt DOUBLE,
    INDEX (user_id, session_id),
    INDEX (event_date, user_id)
);
CREATE TABLE IF NOT EXISTS user_features (
    user_id BIGINT PRIMARY KEY,
    search_active_level VARCHAR(128),
    rec_active_level VARCHAR(128)
);
CREATE TABLE IF NOT EXISTS item_features (
    item_id BIGINT PRIMARY KEY,
    first_level_category_name VARCHAR(255)
);
