-- ============================================
-- 数据库名称：party_learning_system
-- 作用：党建学习资料动态管理系统 - 建库建表
-- 说明：第一次初始化数据库时执行本文件
-- ============================================

DROP DATABASE IF EXISTS party_learning_system;

CREATE DATABASE party_learning_system
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_general_ci;

USE party_learning_system;

-- 1. 资料分类表
CREATE TABLE category (
    category_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '分类编号',
    category_name VARCHAR(50) NOT NULL UNIQUE COMMENT '分类名称',
    description VARCHAR(200) COMMENT '分类说明',
    sort_order INT DEFAULT 0 COMMENT '排序值',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用，0停用'
) COMMENT = '资料分类表';

-- 2. 组织表
CREATE TABLE organization (
    org_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '组织编号',
    org_name VARCHAR(100) NOT NULL UNIQUE COMMENT '组织名称',
    org_type VARCHAR(50) COMMENT '组织类型',
    parent_org_id INT COMMENT '上级组织编号',
    contact_person VARCHAR(50) COMMENT '联系人',
    phone VARCHAR(20) COMMENT '联系电话',
    remark VARCHAR(200) COMMENT '备注',
    CONSTRAINT fk_org_parent
        FOREIGN KEY (parent_org_id) REFERENCES organization(org_id)
) COMMENT = '组织表';

-- 3. 学习人员表
CREATE TABLE learner (
    learner_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '学习人员编号',
    learner_name VARCHAR(50) NOT NULL COMMENT '姓名',
    gender VARCHAR(10) COMMENT '性别',
    department VARCHAR(100) COMMENT '所属部门',
    party_branch VARCHAR(100) COMMENT '所属支部',
    phone VARCHAR(20) COMMENT '联系电话',
    status TINYINT DEFAULT 1 COMMENT '状态：1正常，0停用'
) COMMENT = '学习人员表';

-- 4. 消息来源配置表
CREATE TABLE source_config (
    source_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '来源编号',
    source_name VARCHAR(100) NOT NULL UNIQUE COMMENT '来源名称',
    source_url VARCHAR(300) NOT NULL COMMENT '来源网址',
    source_type VARCHAR(50) COMMENT '来源类型',
    is_enabled TINYINT DEFAULT 1 COMMENT '是否启用：1启用，0停用',
    remark VARCHAR(200) COMMENT '备注'
) COMMENT = '消息来源配置表';

-- 5. 学习资料表
CREATE TABLE article (
    article_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '资料编号',
    title VARCHAR(200) NOT NULL COMMENT '标题',
    publish_date DATE NOT NULL COMMENT '发布日期',
    author_name VARCHAR(50) COMMENT '作者或整理人',
    keyword_text VARCHAR(200) COMMENT '关键词',
    summary VARCHAR(500) COMMENT '摘要',
    content TEXT COMMENT '正文内容',
    source_url VARCHAR(300) COMMENT '原始来源链接',
    source_id INT COMMENT '消息来源编号',
    sync_status VARCHAR(20) DEFAULT '手动录入' COMMENT '同步状态',
    is_manual TINYINT DEFAULT 1 COMMENT '是否人工维护：1是，0否',
    is_key_article TINYINT DEFAULT 0 COMMENT '是否重点资料',
    study_count INT DEFAULT 0 COMMENT '学习次数统计',
    click_count INT DEFAULT 0 COMMENT '浏览次数统计',
    editor_note VARCHAR(300) COMMENT '编辑备注',
    category_id INT NOT NULL COMMENT '分类编号',
    org_id INT NOT NULL COMMENT '发布组织编号',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    CONSTRAINT fk_article_category
        FOREIGN KEY (category_id) REFERENCES category(category_id),
    CONSTRAINT fk_article_org
        FOREIGN KEY (org_id) REFERENCES organization(org_id),
    CONSTRAINT fk_article_source
        FOREIGN KEY (source_id) REFERENCES source_config(source_id)
) COMMENT = '学习资料表';

-- 6. 资料附件表
CREATE TABLE article_attachment (
    attachment_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '附件编号',
    article_id INT NOT NULL COMMENT '资料编号',
    file_name VARCHAR(200) NOT NULL COMMENT '附件名称',
    file_path VARCHAR(300) NOT NULL COMMENT '附件路径',
    upload_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
    CONSTRAINT fk_attachment_article
        FOREIGN KEY (article_id) REFERENCES article(article_id)
) COMMENT = '资料附件表';

-- 7. 学习任务表
CREATE TABLE study_task (
    task_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '任务编号',
    task_title VARCHAR(200) NOT NULL COMMENT '任务标题',
    article_id INT NOT NULL COMMENT '关联资料编号',
    org_id INT NOT NULL COMMENT '发布组织编号',
    start_date DATE NOT NULL COMMENT '开始日期',
    end_date DATE NOT NULL COMMENT '结束日期',
    task_status VARCHAR(20) DEFAULT '未开始' COMMENT '任务状态',
    completed_count INT DEFAULT 0 COMMENT '已完成人数',
    remark VARCHAR(200) COMMENT '备注',
    CONSTRAINT fk_task_article
        FOREIGN KEY (article_id) REFERENCES article(article_id),
    CONSTRAINT fk_task_org
        FOREIGN KEY (org_id) REFERENCES organization(org_id)
) COMMENT = '学习任务表';

-- 8. 学习记录表
CREATE TABLE study_record (
    record_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '学习记录编号',
    task_id INT NOT NULL COMMENT '任务编号',
    learner_id INT NOT NULL COMMENT '学习人员编号',
    study_date DATE NOT NULL COMMENT '学习日期',
    status ENUM('未学习', '学习中', '已学习') NOT NULL DEFAULT '未学习' COMMENT '学习状态',
    study_duration INT DEFAULT 0 COMMENT '学习时长（分钟）',
    score DECIMAL(5,2) DEFAULT 0 COMMENT '测验成绩',
    reflection VARCHAR(500) COMMENT '学习心得',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    CONSTRAINT fk_record_task
        FOREIGN KEY (task_id) REFERENCES study_task(task_id),
    CONSTRAINT fk_record_learner
        FOREIGN KEY (learner_id) REFERENCES learner(learner_id),
    CONSTRAINT uk_task_learner UNIQUE (task_id, learner_id)
) COMMENT = '学习记录表';

-- 9. 同步日志表
CREATE TABLE sync_log (
    log_id INT PRIMARY KEY AUTO_INCREMENT COMMENT '日志编号',
    source_id INT NOT NULL COMMENT '来源编号',
    sync_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '同步时间',
    success_count INT DEFAULT 0 COMMENT '成功条数',
    fail_count INT DEFAULT 0 COMMENT '失败条数',
    log_message VARCHAR(500) COMMENT '日志说明',
    CONSTRAINT fk_log_source
        FOREIGN KEY (source_id) REFERENCES source_config(source_id)
) COMMENT = '同步日志表';

-- 常用索引
CREATE INDEX idx_article_category ON article(category_id);
CREATE INDEX idx_article_org ON article(org_id);
CREATE INDEX idx_article_source ON article(source_id);
CREATE INDEX idx_task_article ON study_task(article_id);
CREATE INDEX idx_task_org ON study_task(org_id);
CREATE INDEX idx_record_task ON study_record(task_id);
CREATE INDEX idx_record_learner ON study_record(learner_id);

-- 基础测试数据：分类
INSERT INTO category (category_name, description, sort_order, status) VALUES
('理论学习', '党的理论相关文章与学习资料', 1, 1),
('政策文件', '政策文件与制度通知', 2, 1),
('会议精神', '重要会议精神与学习摘要', 3, 1),
('党纪党规', '党纪法规和制度学习内容', 4, 1),
('学习通知', '日常学习任务和通知安排', 5, 1);

-- 基础测试数据：组织
INSERT INTO organization (org_name, org_type, parent_org_id, contact_person, phone, remark) VALUES
('学校党委', '党委', NULL, '张老师', '13800000001', '学校最高党组织'),
('学院党委', '党委', 1, '李老师', '13800000002', '学院层级党委'),
('第一党支部', '党支部', 2, '王老师', '13800000003', '学院第一党支部'),
('第二党支部', '党支部', 2, '赵老师', '13800000004', '学院第二党支部');

-- 基础测试数据：学习人员
INSERT INTO learner (learner_name, gender, department, party_branch, phone, status) VALUES
('张三', '男', '计算机学院', '第一党支部', '13900000001', 1),
('李四', '女', '计算机学院', '第一党支部', '13900000002', 1),
('王五', '男', '信息工程学院', '第二党支部', '13900000003', 1);

-- 基础测试数据：消息来源
INSERT INTO source_config (source_name, source_url, source_type, is_enabled, remark) VALUES
('学校党委官网', 'https://example.com/school-party', '官网', 1, '学校党委通知来源'),
('学院党建专栏', 'https://example.com/college-party', '专题栏目', 1, '学院党建学习来源');

-- 基础测试数据：学习资料
INSERT INTO article
(title, publish_date, author_name, keyword_text, summary, content, source_url, source_id, sync_status, is_manual, is_key_article, study_count, click_count, editor_note, category_id, org_id)
VALUES
('关于加强理论学习的通知', '2026-04-01', '办公室', '理论学习,通知', '本通知要求进一步加强党员理论学习。', '这里是通知正文示例内容。', 'https://example.com/article1', 1, '已同步', 0, 1, 0, 0, '同步后已人工审核', 5, 2),
('学习会议精神专题材料', '2026-04-03', '宣传委员', '会议精神,专题学习', '围绕近期重要会议精神开展专题学习。', '这里是专题材料正文示例内容。', NULL, NULL, '手动录入', 1, 1, 0, 0, '由管理员手工录入', 3, 2);

-- 基础测试数据：学习任务
INSERT INTO study_task
(task_title, article_id, org_id, start_date, end_date, task_status, completed_count, remark)
VALUES
('四月第一周理论学习任务', 1, 2, '2026-04-07', '2026-04-14', '进行中', 0, '要求党员在一周内完成学习'),
('会议精神专题学习任务', 2, 2, '2026-04-08', '2026-04-15', '进行中', 0, '围绕近期会议精神开展学习');

-- 基础测试数据：学习记录
INSERT INTO study_record
(task_id, learner_id, study_date, status, study_duration, score, reflection)
VALUES
(1, 1, '2026-04-08', '已学习', 45, 92.50, '已完成通知学习，并记录了重点内容。'),
(1, 2, '2026-04-08', '学习中', 20, 0, '正在学习第一部分内容。');

-- 基础测试数据：附件
INSERT INTO article_attachment (article_id, file_name, file_path) VALUES
(1, '理论学习通知.pdf', '/upload/article1_notice.pdf'),
(2, '会议精神学习提纲.docx', '/upload/article2_outline.docx');

-- 基础测试数据：同步日志
INSERT INTO sync_log (source_id, success_count, fail_count, log_message) VALUES
(1, 1, 0, '首次同步成功'),
(2, 0, 0, '暂未执行同步');
