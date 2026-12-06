"""Generates database/schema.sql (DDL + seed data) from backend/app/problems_data.py.
Usage (from project root):  python tools/generate_schema.py
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("problems_data", ROOT / "backend" / "app" / "problems_data.py")
pd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pd)


def q(s):
    if s is None:
        return "NULL"
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"


DDL = """-- =====================================================================
-- ClueCraft database schema  (database: learnmate_ai)
-- Import with phpMyAdmin: select/create `learnmate_ai` -> Import -> choose this file.
-- WARNING: this DROPS and recreates the ClueCraft tables listed below.
--          Re-importing resets all anonymous learning progress.
--          Old LearnMate login tables (e.g. users/students) are NOT touched.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS `learnmate_ai` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `learnmate_ai`;
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `chat_messages`, `understanding_checks`, `hints`, `attempts`, `progress`,
  `learning_sessions`, `problems`, `topics`, `anonymous_sessions`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `anonymous_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `session_token` VARCHAR(64) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_active_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_anon_token` (`session_token`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `topics` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(100) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  `sort_order` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_topic_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `problems` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `topic_id` INT NOT NULL,
  `title` VARCHAR(150) NOT NULL,
  `difficulty` VARCHAR(20) NOT NULL DEFAULT 'Easy',
  `short_description` VARCHAR(255) NOT NULL,
  `description` TEXT NOT NULL,
  `sample_input` TEXT NOT NULL,
  `sample_output` TEXT NOT NULL,
  `constraints` TEXT NOT NULL,
  `learning_objectives` TEXT NOT NULL COMMENT 'JSON list',
  `required_concepts` TEXT NOT NULL COMMENT 'JSON list',
  `starter_code` TEXT NOT NULL,
  `expected_solution` TEXT NOT NULL COMMENT 'PRIVATE - never returned by public APIs',
  `evaluation_guidance` TEXT NOT NULL COMMENT 'PRIVATE',
  `solution_explanation` TEXT NOT NULL COMMENT 'PRIVATE',
  `sort_order` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_problem_title` (`title`),
  KEY `ix_problems_topic` (`topic_id`),
  CONSTRAINT `fk_problems_topic` FOREIGN KEY (`topic_id`) REFERENCES `topics` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `learning_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `anonymous_session_id` INT NOT NULL,
  `problem_id` INT NOT NULL,
  `current_stage` VARCHAR(20) NOT NULL DEFAULT 'concept',
  `concept_explanation` LONGTEXT NULL,
  `hints_used` INT NOT NULL DEFAULT 0,
  `total_attempts` INT NOT NULL DEFAULT 0,
  `final_status` VARCHAR(30) NULL,
  `test_score` DOUBLE NULL,
  `understanding_status` VARCHAR(20) NULL,
  `understanding_followup` LONGTEXT NULL,
  `solution_revealed` TINYINT(1) NOT NULL DEFAULT 0,
  `solution_json` LONGTEXT NULL,
  `summary_json` LONGTEXT NULL,
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `completed_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `ix_ls_anon` (`anonymous_session_id`),
  KEY `ix_ls_problem` (`problem_id`),
  CONSTRAINT `fk_ls_anon` FOREIGN KEY (`anonymous_session_id`) REFERENCES `anonymous_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ls_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `attempts` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `attempt_number` INT NOT NULL,
  `student_submission` LONGTEXT NOT NULL,
  `ai_feedback` LONGTEXT NULL,
  `assessment_status` VARCHAR(30) NULL,
  `is_final` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attempt_number` (`learning_session_id`, `attempt_number`),
  CONSTRAINT `fk_attempt_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `hints` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `attempt_id` INT NULL,
  `hint_number` INT NOT NULL,
  `hint_content` TEXT NOT NULL,
  `student_code` LONGTEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_hint_number` (`learning_session_id`, `hint_number`),
  CONSTRAINT `fk_hint_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_hint_attempt` FOREIGN KEY (`attempt_id`) REFERENCES `attempts` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `understanding_checks` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `question_number` INT NOT NULL,
  `question` TEXT NOT NULL,
  `question_type` VARCHAR(30) NOT NULL,
  `options` TEXT NULL,
  `correct_answer` TEXT NOT NULL COMMENT 'PRIVATE until the student answers',
  `student_answer` TEXT NULL,
  `evaluation_status` VARCHAR(30) NULL,
  `ai_feedback` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `answered_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `ix_uc_ls` (`learning_session_id`),
  CONSTRAINT `fk_uc_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `progress` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `anonymous_session_id` INT NOT NULL,
  `problem_id` INT NOT NULL,
  `is_completed` TINYINT(1) NOT NULL DEFAULT 0,
  `attempts_count` INT NOT NULL DEFAULT 0,
  `hints_count` INT NOT NULL DEFAULT 0,
  `test_score` DOUBLE NULL,
  `understanding_status` VARCHAR(20) NULL,
  `completed_at` DATETIME NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_progress` (`anonymous_session_id`, `problem_id`),
  CONSTRAINT `fk_progress_anon` FOREIGN KEY (`anonymous_session_id`) REFERENCES `anonymous_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_progress_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `chat_messages` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `role` VARCHAR(10) NOT NULL,
  `content` TEXT NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_chat_ls` (`learning_session_id`),
  CONSTRAINT `fk_chat_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------- seed data
"""

out = [DDL]
topic_id = {}
for i, (name, desc, order) in enumerate(pd.TOPICS, 1):
    topic_id[name] = i
    out.append(f"INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES ({i},{q(name)},{q(desc)},{order});")
out.append("")
cols = ("id,topic_id,title,difficulty,short_description,description,sample_input,sample_output,constraints,learning_objectives,"
        "required_concepts,starter_code,expected_solution,evaluation_guidance,solution_explanation,sort_order").split(",")
for i, p in enumerate(pd.get_problems(), 1):
    vals = [str(i), str(topic_id[p["topic"]]), q(p["title"]), q(p["difficulty"]), q(p["short_description"]), q(p["description"]),
            q(p["sample_input"]), q(p["sample_output"]), q(p["constraints"]),
            q(json.dumps(p["learning_objectives"], ensure_ascii=False)), q(json.dumps(p["required_concepts"], ensure_ascii=False)),
            q(p["starter_code"]), q(p["expected_solution"]), q(p["evaluation_guidance"]), q(p["solution_explanation"]), str(p["sort_order"])]
    out.append("INSERT INTO `problems` (" + ",".join(f"`{c}`" for c in cols) + ") VALUES (" + ",".join(vals) + ");")
(ROOT / "database" / "schema.sql").write_text("\n".join(out) + "\n", encoding="utf-8")
print("Wrote database/schema.sql with", len(pd.get_problems()), "problems")
