-- Core 5-table schema for initial project scope (MySQL 8.0)

CREATE DATABASE IF NOT EXISTS party_learning_system
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_general_ci;

USE party_learning_system;

-- Rebuild mode: drop existing tables first (will clear old data).
SET FOREIGN_KEY_CHECKS = 0;
DROP VIEW IF EXISTS vw_article_overview;
DROP TRIGGER IF EXISTS trg_article_before_insert_validate;
DROP PROCEDURE IF EXISTS sp_delete_source_with_articles;
DROP PROCEDURE IF EXISTS sp_update_article_with_source;
DROP TABLE IF EXISTS ingest_run_log;
DROP TABLE IF EXISTS article_delete_history;
DROP TABLE IF EXISTS favorite_article;
DROP TABLE IF EXISTS learning_record;
DROP TABLE IF EXISTS study_record;
DROP TABLE IF EXISTS study_task;
DROP TABLE IF EXISTS article_attachment;
DROP TABLE IF EXISTS sync_log;
DROP TABLE IF EXISTS article;
DROP TABLE IF EXISTS user_account;
DROP TABLE IF EXISTS learner;
DROP TABLE IF EXISTS source_config;
DROP TABLE IF EXISTS organization;
DROP TABLE IF EXISTS category;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE IF NOT EXISTS category (
    category_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    category_name VARCHAR(50) NOT NULL UNIQUE,
    description TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    status TINYINT NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS organization (
    org_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    org_name VARCHAR(100) NOT NULL UNIQUE,
    org_type VARCHAR(50),
    parent_org_id BIGINT NULL,
    contact_person VARCHAR(50),
    phone VARCHAR(20),
    remark TEXT,
    CONSTRAINT fk_organization_parent
        FOREIGN KEY (parent_org_id) REFERENCES organization(org_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS learner (
    learner_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    learner_name VARCHAR(50) NOT NULL,
    gender VARCHAR(10),
    department VARCHAR(100),
    party_branch VARCHAR(100),
    phone VARCHAR(20),
    status TINYINT NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS source_config (
    source_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    source_name VARCHAR(100) NOT NULL UNIQUE,
    source_display_name VARCHAR(100),
    source_url VARCHAR(500) NOT NULL,
    source_type VARCHAR(50) NOT NULL DEFAULT 'mock',
    is_enabled TINYINT NOT NULL DEFAULT 1,
    fetch_interval_minutes INT NOT NULL DEFAULT 60,
    parser_name VARCHAR(100),
    remark TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user_account (
    account_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    learner_id BIGINT NOT NULL UNIQUE,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    is_active TINYINT NOT NULL DEFAULT 1,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_user_account_learner
        FOREIGN KEY (learner_id) REFERENCES learner(learner_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS article (
    article_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(300) NOT NULL,
    publish_date DATE NOT NULL,
    author_name VARCHAR(50),
    keyword_text VARCHAR(300),
    summary TEXT,
    content TEXT,
    source_url VARCHAR(500),
    source_id BIGINT NULL,
    category_id BIGINT NOT NULL,
    org_id BIGINT NOT NULL,
    sync_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    is_manual TINYINT NOT NULL DEFAULT 1,
    is_key_article TINYINT NOT NULL DEFAULT 0,
    study_count INT NOT NULL DEFAULT 0,
    click_count INT NOT NULL DEFAULT 0,
    editor_note VARCHAR(300),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_article_source_url UNIQUE (source_url),
    CONSTRAINT fk_article_source
        FOREIGN KEY (source_id) REFERENCES source_config(source_id),
    CONSTRAINT fk_article_category
        FOREIGN KEY (category_id) REFERENCES category(category_id),
    CONSTRAINT fk_article_org
        FOREIGN KEY (org_id) REFERENCES organization(org_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS favorite_article (
    favorite_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    learner_id BIGINT NOT NULL,
    article_id BIGINT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_favorite_learner_article UNIQUE (learner_id, article_id),
    CONSTRAINT fk_favorite_learner
        FOREIGN KEY (learner_id) REFERENCES learner(learner_id),
    CONSTRAINT fk_favorite_article
        FOREIGN KEY (article_id) REFERENCES article(article_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ingest_run_log (
    run_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at DATETIME NULL,
    total_fetched_count INT NOT NULL DEFAULT 0,
    total_inserted_count INT NOT NULL DEFAULT 0,
    total_updated_count INT NOT NULL DEFAULT 0,
    total_skipped_existing_count INT NOT NULL DEFAULT 0,
    total_failed_count INT NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'success',
    message VARCHAR(500)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS article_delete_history (
    delete_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    article_id BIGINT NOT NULL,
    title VARCHAR(300) NOT NULL,
    source_url VARCHAR(500),
    source_id BIGINT NULL,
    category_id BIGINT NULL,
    org_id BIGINT NULL,
    publish_date DATE NULL,
    sync_status VARCHAR(20),
    favorite_count INT NOT NULL DEFAULT 0,
    deleted_by_learner_id BIGINT NULL,
    delete_reason VARCHAR(300),
    deleted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_article_delete_history_learner
        FOREIGN KEY (deleted_by_learner_id) REFERENCES learner(learner_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE INDEX idx_article_updated_at ON article(updated_at);
CREATE INDEX idx_article_category_id ON article(category_id);
CREATE INDEX idx_article_org_id ON article(org_id);
CREATE INDEX idx_source_enabled ON source_config(is_enabled);
CREATE INDEX idx_user_account_username ON user_account(username);
CREATE INDEX idx_user_account_learner_id ON user_account(learner_id);
CREATE INDEX idx_favorite_learner_id ON favorite_article(learner_id);
CREATE INDEX idx_favorite_article_id ON favorite_article(article_id);
CREATE INDEX idx_ingest_run_started_at ON ingest_run_log(started_at);
CREATE INDEX idx_delete_history_deleted_at ON article_delete_history(deleted_at);
CREATE INDEX idx_delete_history_article_id ON article_delete_history(article_id);
