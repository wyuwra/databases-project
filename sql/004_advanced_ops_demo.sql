USE party_learning_system;

-- Prepare stable demo data.
DELETE fa
FROM favorite_article AS fa
INNER JOIN article AS a ON a.article_id = fa.article_id
WHERE a.source_url LIKE 'https://demo.local/advanced-%';

DELETE FROM article
WHERE source_url LIKE 'https://demo.local/advanced-%';

DELETE FROM source_config
WHERE source_name LIKE 'advanced_%';

INSERT IGNORE INTO category (category_name, description, sort_order, status)
VALUES
    ('advanced_news', 'demo category for advanced SQL operations', 10, 1),
    ('advanced_policy', 'target category for update procedure demo', 11, 1);

INSERT IGNORE INTO organization (org_name, org_type, contact_person, phone, remark)
VALUES
    ('advanced_org', 'demo', 'advanced_admin', '13800000002', 'demo organization for advanced SQL operations'),
    ('advanced_org_target', 'demo', 'advanced_admin', '13800000003', 'target organization for update procedure demo');

INSERT IGNORE INTO learner (learner_name, gender, department, party_branch, phone, status)
VALUES ('advanced_user', 'M', 'database', 'demo_branch', '13800000004', 1);

SET @cat_news := (SELECT category_id FROM category WHERE category_name = 'advanced_news');
SET @cat_policy := (SELECT category_id FROM category WHERE category_name = 'advanced_policy');
SET @org_demo := (SELECT org_id FROM organization WHERE org_name = 'advanced_org');
SET @org_target := (SELECT org_id FROM organization WHERE org_name = 'advanced_org_target');
SET @learner_demo := (SELECT learner_id FROM learner WHERE learner_name = 'advanced_user' ORDER BY learner_id LIMIT 1);

-- 1. Trigger insert success demo.
INSERT INTO source_config
    (source_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
VALUES
    ('advanced_trigger_source', 'https://demo.local/advanced-trigger-source', 'rss', 1, 60, 'rss_default', 'trigger success demo');

SET @trigger_source_id := LAST_INSERT_ID();

INSERT INTO article
    (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
     sync_status, is_manual, is_key_article, study_count, click_count)
VALUES
    ('Advanced trigger valid article', CURDATE(), 'valid insert checked by trigger', 'valid content',
     'https://demo.local/advanced-trigger-success', @trigger_source_id, @cat_news, @org_demo,
     'synced', 0, 0, 0, 0);

SELECT 'trigger_insert_success' AS demo_case, article_id, title
FROM article
WHERE source_url = 'https://demo.local/advanced-trigger-success';

-- 2. Trigger insert failure demo. The handler keeps this demo script running.
DROP PROCEDURE IF EXISTS sp_demo_trigger_insert_failure;

DELIMITER //

CREATE PROCEDURE sp_demo_trigger_insert_failure(
    IN p_source_id BIGINT,
    IN p_category_id BIGINT,
    IN p_org_id BIGINT
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        SELECT 'trigger_insert_failure' AS demo_case,
               'failed as expected: invalid article was rejected by trigger' AS result;
    END;

    INSERT INTO article
        (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
         sync_status, is_manual, is_key_article, study_count, click_count)
    VALUES
        ('', DATE_ADD(CURDATE(), INTERVAL 1 DAY), 'invalid insert', 'invalid content',
         'ftp://demo.local/advanced-trigger-failure', p_source_id, p_category_id, p_org_id,
         'synced', 0, 0, 0, 0);

    SELECT 'trigger_insert_failure' AS demo_case,
           'unexpected success' AS result;
END//

DELIMITER ;

CALL sp_demo_trigger_insert_failure(@trigger_source_id, @cat_news, @org_demo);

SELECT 'trigger_failure_row_count' AS demo_case,
       COUNT(*) AS invalid_rows
FROM article
WHERE source_url = 'ftp://demo.local/advanced-trigger-failure';

-- 3. Transactional delete success demo: source, article, and favorites are deleted atomically.
INSERT INTO source_config
    (source_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
VALUES
    ('advanced_delete_success_source', 'https://demo.local/advanced-delete-success-source', 'rss', 1, 60, 'rss_default', 'delete success demo');

SET @delete_success_source_id := LAST_INSERT_ID();

INSERT INTO article
    (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
     sync_status, is_manual, is_key_article, study_count, click_count)
VALUES
    ('Advanced delete success article', CURDATE(), 'delete success summary', 'delete success content',
     'https://demo.local/advanced-delete-success', @delete_success_source_id, @cat_news, @org_demo,
     'synced', 0, 0, 0, 0);

SET @delete_success_article_id := LAST_INSERT_ID();

INSERT INTO favorite_article (learner_id, article_id)
VALUES (@learner_demo, @delete_success_article_id);

SELECT 'delete_success_before' AS demo_case,
       (SELECT COUNT(*) FROM source_config WHERE source_id = @delete_success_source_id) AS source_count,
       (SELECT COUNT(*) FROM article WHERE source_id = @delete_success_source_id) AS article_count,
       (SELECT COUNT(*) FROM favorite_article WHERE article_id = @delete_success_article_id) AS favorite_count;

CALL sp_delete_source_with_articles(@delete_success_source_id);

SELECT 'delete_success_after' AS demo_case,
       (SELECT COUNT(*) FROM source_config WHERE source_id = @delete_success_source_id) AS source_count,
       (SELECT COUNT(*) FROM article WHERE source_id = @delete_success_source_id) AS article_count,
       (SELECT COUNT(*) FROM favorite_article WHERE article_id = @delete_success_article_id) AS favorite_count;

-- 4. Transactional delete failure demo: forced error triggers rollback.
INSERT INTO source_config
    (source_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
VALUES
    ('advanced_delete_failure_source', 'https://demo.local/advanced-delete-failure-source', 'rss', 1, 60, 'rss_default', 'delete rollback demo');

SET @delete_failure_source_id := LAST_INSERT_ID();

INSERT INTO article
    (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
     sync_status, is_manual, is_key_article, study_count, click_count)
VALUES
    ('Advanced delete rollback article', CURDATE(), 'delete rollback summary', 'delete rollback content',
     'https://demo.local/advanced-delete-failure', @delete_failure_source_id, @cat_news, @org_demo,
     'synced', 0, 0, 0, 0);

SET @delete_failure_article_id := LAST_INSERT_ID();

INSERT INTO favorite_article (learner_id, article_id)
VALUES (@learner_demo, @delete_failure_article_id);

DROP PROCEDURE IF EXISTS sp_demo_delete_rollback;

DELIMITER //

CREATE PROCEDURE sp_demo_delete_rollback(IN p_source_id BIGINT)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SELECT 'delete_failure_rollback' AS demo_case,
               'failed as expected: transaction was rolled back' AS result;
    END;

    START TRANSACTION;

    DELETE fa
    FROM favorite_article AS fa
    INNER JOIN article AS a ON a.article_id = fa.article_id
    WHERE a.source_id = p_source_id;

    DELETE FROM article
    WHERE source_id = p_source_id;

    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'forced delete failure for rollback demo';

    DELETE FROM source_config
    WHERE source_id = p_source_id;

    COMMIT;
END//

DELIMITER ;

CALL sp_demo_delete_rollback(@delete_failure_source_id);

SELECT 'delete_failure_after_rollback' AS demo_case,
       (SELECT COUNT(*) FROM source_config WHERE source_id = @delete_failure_source_id) AS source_count,
       (SELECT COUNT(*) FROM article WHERE source_id = @delete_failure_source_id) AS article_count,
       (SELECT COUNT(*) FROM favorite_article WHERE article_id = @delete_failure_article_id) AS favorite_count;

-- 5. Stored procedure update success demo: article and related source are updated together.
INSERT INTO source_config
    (source_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
VALUES
    ('advanced_update_source', 'https://demo.local/advanced-update-source', 'rss', 1, 60, 'rss_default', 'update procedure demo');

SET @update_source_id := LAST_INSERT_ID();

INSERT INTO article
    (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
     sync_status, is_manual, is_key_article, study_count, click_count)
VALUES
    ('Advanced update procedure article', CURDATE(), 'update summary', 'update content',
     'https://demo.local/advanced-update-success', @update_source_id, @cat_news, @org_demo,
     'synced', 0, 0, 0, 0);

SET @update_article_id := LAST_INSERT_ID();

CALL sp_update_article_with_source(
    @update_article_id,
    @cat_policy,
    @org_target,
    'reviewed',
    'updated by stored procedure success demo',
    120,
    'rss_reviewed'
);

SELECT 'update_success_after' AS demo_case,
       a.article_id,
       a.category_id,
       a.org_id,
       a.sync_status,
       a.editor_note,
       s.fetch_interval_minutes,
       s.parser_name
FROM article AS a
INNER JOIN source_config AS s ON s.source_id = a.source_id
WHERE a.article_id = @update_article_id;

-- 6. Stored procedure update failure demo: invalid category causes rollback.
DROP PROCEDURE IF EXISTS sp_demo_update_failure;

DELIMITER //

CREATE PROCEDURE sp_demo_update_failure(IN p_article_id BIGINT)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        SELECT 'update_failure_rollback' AS demo_case,
               'failed as expected: invalid update was rolled back' AS result;
    END;

    CALL sp_update_article_with_source(
        p_article_id,
        999999999,
        @org_demo,
        'bad_status',
        'this note should not be saved',
        -1,
        'bad_parser'
    );

    SELECT 'update_failure_rollback' AS demo_case,
           'unexpected success' AS result;
END//

DELIMITER ;

CALL sp_demo_update_failure(@update_article_id);

SELECT 'update_failure_after_rollback' AS demo_case,
       a.article_id,
       a.category_id,
       a.org_id,
       a.sync_status,
       a.editor_note,
       s.fetch_interval_minutes,
       s.parser_name
FROM article AS a
INNER JOIN source_config AS s ON s.source_id = a.source_id
WHERE a.article_id = @update_article_id;

-- 7. View query demos: all queries below read from vw_article_overview.
SELECT 'view_recent_articles' AS demo_case,
       article_id,
       title,
       category_name,
       org_name,
       source_name,
       sync_status,
       favorite_count,
       updated_at
FROM vw_article_overview
ORDER BY updated_at DESC
LIMIT 10;

SELECT 'view_favorite_top' AS demo_case,
       article_id,
       title,
       category_name,
       source_name,
       favorite_count
FROM vw_article_overview
ORDER BY favorite_count DESC, updated_at DESC
LIMIT 5;

SELECT 'view_rss_synced_articles' AS demo_case,
       article_id,
       title,
       source_name,
       source_type,
       sync_status
FROM vw_article_overview
WHERE source_type = 'rss'
ORDER BY publish_date DESC
LIMIT 10;
