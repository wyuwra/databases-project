USE party_learning_system;

INSERT IGNORE INTO category (category_name, description, sort_order, status)
VALUES ('news', 'real rss news data', 1, 1);

INSERT IGNORE INTO organization (org_name, org_type, contact_person, phone)
VALUES ('demo_org', 'team', 'admin', '13800000000');

INSERT IGNORE INTO learner (learner_name, gender, department, party_branch, phone, status)
VALUES ('demo_user', 'M', 'cs', 'branch_1', '13800000001', 1);

INSERT IGNORE INTO learner (learner_name, gender, department, party_branch, phone, status)
VALUES ('管理员', 'M', 'system', 'admin_branch', '13800000002', 1);

INSERT IGNORE INTO user_account
    (learner_id, username, password_hash, role, is_active)
VALUES
    (
        (SELECT learner_id FROM learner WHERE learner_name = '管理员' ORDER BY learner_id ASC LIMIT 1),
        'admin',
        'pbkdf2_sha256$120000$admin_demo_salt$9b3361b4a1b9924855d2999b8827038ebec13f5afe47ff3b200f1068ebdf725f',
        'admin',
        1
    ),
    (
        (SELECT learner_id FROM learner WHERE learner_name = 'demo_user' ORDER BY learner_id ASC LIMIT 1),
        'demo',
        'pbkdf2_sha256$120000$demo_user_salt$5ccbac5d06b69b0519a14ed95a519be6828a8e51771df7344dd7dff824ab6f2e',
        'user',
        1
    );

-- User selected sources: 1, 2, 3
INSERT IGNORE INTO source_config
    (source_name, source_display_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
VALUES
    ('people_ywkx', '人民网-要闻快讯', 'http://www.people.com.cn/rss/ywkx.xml', 'rss', 1, 60, 'rss_default', 'selected source 1'),
    ('people_politics', '人民网-时政', 'http://www.people.com.cn/rss/politics.xml', 'rss', 1, 60, 'rss_default', 'selected source 2'),
    ('chinadaily_china', 'China Daily-中国新闻', 'http://www.chinadaily.com.cn/rss/china_rss.xml', 'rss', 1, 60, 'rss_default', 'selected source 3');
