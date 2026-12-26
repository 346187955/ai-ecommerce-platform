-- ============================================================
-- AI 电商平台 MySQL 8.0 表结构
-- 字符集 utf8mb4，InnoDB，含查询索引与幂等建表语句
-- ============================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS ai_ecommerce DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ai_ecommerce;

-- 角色与权限（RBAC）
CREATE TABLE IF NOT EXISTS roles (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(40) NOT NULL COMMENT '角色编码',
  name VARCHAR(60) NOT NULL COMMENT '角色名称',
  description VARCHAR(255) NOT NULL DEFAULT '' COMMENT '说明',
  permissions JSON NOT NULL COMMENT '权限点数组',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_roles_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色表';

-- 店铺
CREATE TABLE IF NOT EXISTS stores (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(40) NOT NULL COMMENT '店铺编码',
  name VARCHAR(100) NOT NULL COMMENT '店铺名称',
  description VARCHAR(500) NOT NULL DEFAULT '' COMMENT '店铺简介',
  logo_url VARCHAR(500) NOT NULL DEFAULT '' COMMENT '店铺 Logo',
  owner_id BIGINT UNSIGNED NULL COMMENT '负责人 ID',
  status VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'active/frozen',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_stores_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='店铺表';

-- 用户
CREATE TABLE IF NOT EXISTS users (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(64) NOT NULL COMMENT '登录名',
  email VARCHAR(128) NULL COMMENT '邮箱',
  phone VARCHAR(32) NULL COMMENT '手机号',
  password_hash VARCHAR(255) NOT NULL COMMENT 'scrypt 密码摘要',
  nickname VARCHAR(64) NOT NULL DEFAULT '' COMMENT '昵称',
  role_id BIGINT UNSIGNED NOT NULL DEFAULT 2 COMMENT '角色 ID',
  store_id BIGINT UNSIGNED NULL COMMENT '所属店铺',
  status VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'active/disabled',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_login_at DATETIME NULL COMMENT '最后登录时间',
  UNIQUE KEY uk_users_username (username),
  UNIQUE KEY uk_users_email (email),
  UNIQUE KEY uk_users_phone (phone),
  KEY idx_users_status_role (status, role_id),
  CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id),
  CONSTRAINT fk_users_store FOREIGN KEY (store_id) REFERENCES stores(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

-- 商品分类
CREATE TABLE IF NOT EXISTS categories (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(64) NOT NULL COMMENT '分类名称',
  parent_id BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '父分类',
  sort_order INT NOT NULL DEFAULT 0 COMMENT '排序',
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  UNIQUE KEY uk_categories_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品分类表';

-- 商品
CREATE TABLE IF NOT EXISTS products (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  store_id BIGINT UNSIGNED NOT NULL COMMENT '店铺 ID',
  category_id BIGINT UNSIGNED NULL COMMENT '分类 ID',
  sku VARCHAR(64) NOT NULL COMMENT 'SKU 编码',
  title VARCHAR(200) NOT NULL COMMENT '商品标题',
  subtitle VARCHAR(300) NOT NULL DEFAULT '' COMMENT '卖点副标题',
  description TEXT COMMENT '商品详情',
  price_cents INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '售价（分）',
  original_price_cents INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '划线价（分）',
  stock INT NOT NULL DEFAULT 0 COMMENT '库存',
  sales INT NOT NULL DEFAULT 0 COMMENT '累计销量',
  status VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'draft/active/off',
  cover_url VARCHAR(500) NOT NULL DEFAULT '' COMMENT '主图地址',
  ai_generated TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否 AI 生成素材',
  tags JSON NULL COMMENT '标签数组',
  external_id VARCHAR(128) NULL COMMENT '第三方平台商品 ID',
  channel VARCHAR(32) NOT NULL DEFAULT 'self' COMMENT '来源渠道',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_store_sku (store_id, sku),
  KEY idx_products_store_status (store_id, status),
  KEY idx_products_category (category_id),
  KEY idx_products_sales (sales),
  KEY idx_products_external (external_id),
  CONSTRAINT fk_products_store FOREIGN KEY (store_id) REFERENCES stores(id),
  CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品表';

-- 订单
CREATE TABLE IF NOT EXISTS orders (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_no VARCHAR(40) NOT NULL COMMENT '订单号',
  user_id BIGINT UNSIGNED NULL COMMENT '下单用户',
  store_id BIGINT UNSIGNED NOT NULL COMMENT '店铺 ID',
  total_cents INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '订单总额（分）',
  status VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending/paid/shipped/completed/cancelled',
  channel VARCHAR(32) NOT NULL DEFAULT 'self' COMMENT '下单渠道',
  receiver_name VARCHAR(64) NOT NULL DEFAULT '',
  receiver_phone VARCHAR(32) NOT NULL DEFAULT '',
  receiver_address VARCHAR(255) NOT NULL DEFAULT '',
  remark VARCHAR(500) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  paid_at DATETIME NULL,
  UNIQUE KEY uk_orders_no (order_no),
  KEY idx_orders_status_created (status, created_at),
  KEY idx_orders_store (store_id),
  CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_orders_store FOREIGN KEY (store_id) REFERENCES stores(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单表';

-- 订单明细
CREATE TABLE IF NOT EXISTS order_items (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  product_id BIGINT UNSIGNED NOT NULL,
  product_title VARCHAR(200) NOT NULL,
  sku VARCHAR(64) NOT NULL,
  price_cents INT UNSIGNED NOT NULL,
  quantity INT NOT NULL DEFAULT 1,
  KEY idx_order_items_order (order_id),
  CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单明细表';

-- 第三方渠道账号
CREATE TABLE IF NOT EXISTS channel_accounts (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  platform VARCHAR(32) NOT NULL COMMENT 'taobao/tmall/douyin/pdd',
  name VARCHAR(100) NOT NULL COMMENT '账号名称',
  app_key VARCHAR(128) NOT NULL DEFAULT '' COMMENT '开放平台 AppKey',
  app_secret_masked VARCHAR(64) NOT NULL DEFAULT '' COMMENT '脱敏密钥',
  access_token_masked VARCHAR(64) NOT NULL DEFAULT '' COMMENT '脱敏令牌',
  status VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'active/pending/disabled',
  last_sync_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_channel_accounts_platform (platform)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='第三方渠道账号表';

-- 渠道同步日志
CREATE TABLE IF NOT EXISTS sync_logs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  channel_account_id BIGINT UNSIGNED NULL,
  platform VARCHAR(32) NOT NULL,
  direction VARCHAR(20) NOT NULL COMMENT 'pull/push',
  status VARCHAR(20) NOT NULL COMMENT 'success/failed/running',
  items_count INT NOT NULL DEFAULT 0,
  message VARCHAR(500) NOT NULL DEFAULT '',
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at DATETIME NULL,
  KEY idx_sync_logs_started (started_at),
  KEY idx_sync_logs_platform (platform, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='渠道同步日志表';

-- AI 任务记录
CREATE TABLE IF NOT EXISTS ai_tasks (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  task_type VARCHAR(40) NOT NULL COMMENT 'copywriting/image/analyze/workflow',
  status VARCHAR(20) NOT NULL DEFAULT 'success',
  provider VARCHAR(40) NOT NULL DEFAULT 'demo',
  input_json JSON NOT NULL,
  output_json JSON NOT NULL,
  error VARCHAR(500) NOT NULL DEFAULT '',
  created_by BIGINT UNSIGNED NULL,
  duration_ms INT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_ai_tasks_created (created_at),
  KEY idx_ai_tasks_type (task_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 任务审计表';

-- 异步后台任务
CREATE TABLE IF NOT EXISTS background_jobs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_type VARCHAR(40) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'queued' COMMENT 'queued/running/success/failed',
  progress INT NOT NULL DEFAULT 0,
  payload JSON NOT NULL,
  result JSON NOT NULL,
  error VARCHAR(500) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_jobs_status_created (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='异步任务表';

SET FOREIGN_KEY_CHECKS = 1;
