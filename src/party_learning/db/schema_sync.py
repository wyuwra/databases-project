from sqlalchemy import Engine, text

from party_learning.core.auth import hash_password


def ensure_source_config_columns(engine: Engine) -> None:
    """
    Backfill columns for legacy databases.
    Old `source_config` may miss newer display and parser columns.
    """
    with engine.begin() as conn:
        try:
            rows = conn.execute(text("SHOW COLUMNS FROM source_config")).fetchall()
        except Exception:
            return

        existing = {str(r[0]) for r in rows}

        if "fetch_interval_minutes" not in existing:
            conn.execute(
                text(
                    "ALTER TABLE source_config "
                    "ADD COLUMN fetch_interval_minutes INT NOT NULL DEFAULT 60 AFTER is_enabled"
                )
            )
            existing.add("fetch_interval_minutes")

        if "parser_name" not in existing:
            conn.execute(
                text(
                    "ALTER TABLE source_config "
                    "ADD COLUMN parser_name VARCHAR(100) NULL"
                )
            )

        if "source_display_name" not in existing:
            conn.execute(
                text(
                    "ALTER TABLE source_config "
                    "ADD COLUMN source_display_name VARCHAR(100) NULL AFTER source_name"
                )
            )

        conn.execute(
            text(
                """
                UPDATE source_config
                SET source_display_name = CASE source_name
                    WHEN 'people_ywkx' THEN '人民网-要闻快讯'
                    WHEN 'people_politics' THEN '人民网-时政'
                    WHEN 'chinadaily_china' THEN 'China Daily-中国新闻'
                    ELSE source_display_name
                END
                WHERE source_display_name IS NULL OR source_display_name = ''
                """
            )
        )


def ensure_default_user_accounts(engine: Engine) -> None:
    """Create demo login accounts when the database has no account data yet."""
    with engine.begin() as conn:
        try:
            account_count = int(conn.execute(text("SELECT COUNT(*) FROM user_account")).scalar() or 0)
        except Exception:
            return

        if account_count > 0:
            return

        conn.execute(
            text(
                """
                INSERT INTO learner (learner_name, gender, department, party_branch, phone, status)
                SELECT '管理员', 'M', 'system', 'admin_branch', '13800000002', 1
                WHERE NOT EXISTS (
                    SELECT 1 FROM learner WHERE learner_name = '管理员'
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO learner (learner_name, gender, department, party_branch, phone, status)
                SELECT 'demo_user', 'M', 'cs', 'branch_1', '13800000001', 1
                WHERE NOT EXISTS (
                    SELECT 1 FROM learner WHERE learner_name = 'demo_user'
                )
                """
            )
        )

        admin_learner_id = conn.execute(
            text("SELECT learner_id FROM learner WHERE learner_name = '管理员' ORDER BY learner_id ASC LIMIT 1")
        ).scalar()
        demo_learner_id = conn.execute(
            text("SELECT learner_id FROM learner WHERE learner_name = 'demo_user' ORDER BY learner_id ASC LIMIT 1")
        ).scalar()

        conn.execute(
            text(
                """
                INSERT INTO user_account
                    (learner_id, username, password_hash, role, is_active)
                VALUES
                    (:learner_id, 'admin', :password_hash, 'admin', 1)
                """
            ),
            {"learner_id": admin_learner_id, "password_hash": hash_password("admin123")},
        )
        conn.execute(
            text(
                """
                INSERT INTO user_account
                    (learner_id, username, password_hash, role, is_active)
                VALUES
                    (:learner_id, 'demo', :password_hash, 'user', 1)
                """
            ),
            {"learner_id": demo_learner_id, "password_hash": hash_password("demo123")},
        )
