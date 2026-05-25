USE party_learning_system;

DROP VIEW IF EXISTS vw_article_overview;
DROP TRIGGER IF EXISTS trg_article_before_insert_validate;
DROP PROCEDURE IF EXISTS sp_delete_source_with_articles;
DROP PROCEDURE IF EXISTS sp_update_article_with_source;

DELIMITER //

CREATE TRIGGER trg_article_before_insert_validate
BEFORE INSERT ON article
FOR EACH ROW
BEGIN
    IF NEW.title IS NULL OR TRIM(NEW.title) = '' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article title cannot be empty';
    END IF;

    IF NEW.publish_date IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article publish_date cannot be null';
    END IF;

    IF NEW.publish_date > CURDATE() THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article publish_date cannot be in the future';
    END IF;

    IF NEW.source_url IS NOT NULL
        AND TRIM(NEW.source_url) <> ''
        AND NEW.source_url NOT REGEXP '^https?://' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article source_url must start with http:// or https://';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM category
        WHERE category_id = NEW.category_id AND status = 1
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article category_id must reference an active category';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM organization
        WHERE org_id = NEW.org_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article org_id must reference an existing organization';
    END IF;

    IF NEW.source_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM source_config
            WHERE source_id = NEW.source_id
        ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article source_id must reference an existing source';
    END IF;
END//

CREATE PROCEDURE sp_delete_source_with_articles(IN p_source_id BIGINT)
BEGIN
    DECLARE v_source_count INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT COUNT(*)
    INTO v_source_count
    FROM source_config
    WHERE source_id = p_source_id;

    IF v_source_count = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'source does not exist';
    END IF;

    DELETE fa
    FROM favorite_article AS fa
    INNER JOIN article AS a ON a.article_id = fa.article_id
    WHERE a.source_id = p_source_id;

    DELETE FROM article
    WHERE source_id = p_source_id;

    DELETE FROM source_config
    WHERE source_id = p_source_id;

    COMMIT;
END//

CREATE PROCEDURE sp_update_article_with_source(
    IN p_article_id BIGINT,
    IN p_category_id BIGINT,
    IN p_org_id BIGINT,
    IN p_sync_status VARCHAR(20),
    IN p_editor_note VARCHAR(300),
    IN p_fetch_interval_minutes INT,
    IN p_parser_name VARCHAR(100)
)
BEGIN
    DECLARE v_article_count INT DEFAULT 0;
    DECLARE v_category_count INT DEFAULT 0;
    DECLARE v_org_count INT DEFAULT 0;
    DECLARE v_source_id BIGINT DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT COUNT(*)
    INTO v_article_count
    FROM article
    WHERE article_id = p_article_id;

    IF v_article_count = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'article does not exist';
    END IF;

    SELECT COUNT(*)
    INTO v_category_count
    FROM category
    WHERE category_id = p_category_id AND status = 1;

    IF v_category_count = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'target category does not exist or is disabled';
    END IF;

    SELECT COUNT(*)
    INTO v_org_count
    FROM organization
    WHERE org_id = p_org_id;

    IF v_org_count = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'target organization does not exist';
    END IF;

    IF p_fetch_interval_minutes IS NULL OR p_fetch_interval_minutes <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'fetch interval must be greater than 0';
    END IF;

    SELECT source_id
    INTO v_source_id
    FROM article
    WHERE article_id = p_article_id
    FOR UPDATE;

    UPDATE article
    SET category_id = p_category_id,
        org_id = p_org_id,
        sync_status = p_sync_status,
        editor_note = p_editor_note
    WHERE article_id = p_article_id;

    IF v_source_id IS NOT NULL THEN
        UPDATE source_config
        SET fetch_interval_minutes = p_fetch_interval_minutes,
            parser_name = p_parser_name
        WHERE source_id = v_source_id;
    END IF;

    COMMIT;
END//

DELIMITER ;

CREATE VIEW vw_article_overview AS
SELECT
    a.article_id,
    a.title,
    a.publish_date,
    a.sync_status,
    a.is_manual,
    a.is_key_article,
    a.study_count,
    a.click_count,
    a.source_url,
    a.created_at,
    a.updated_at,
    c.category_id,
    c.category_name,
    o.org_id,
    o.org_name,
    o.org_type,
    s.source_id,
    COALESCE(NULLIF(s.source_display_name, ''), s.source_name) AS source_name,
    s.source_type,
    s.is_enabled AS source_enabled,
    COUNT(fa.favorite_id) AS favorite_count
FROM article AS a
INNER JOIN category AS c ON c.category_id = a.category_id
INNER JOIN organization AS o ON o.org_id = a.org_id
LEFT JOIN source_config AS s ON s.source_id = a.source_id
LEFT JOIN favorite_article AS fa ON fa.article_id = a.article_id
GROUP BY
    a.article_id,
    a.title,
    a.publish_date,
    a.sync_status,
    a.is_manual,
    a.is_key_article,
    a.study_count,
    a.click_count,
    a.source_url,
    a.created_at,
    a.updated_at,
    c.category_id,
    c.category_name,
    o.org_id,
    o.org_name,
    o.org_type,
    s.source_id,
    s.source_display_name,
    s.source_name,
    s.source_type,
    s.is_enabled;
